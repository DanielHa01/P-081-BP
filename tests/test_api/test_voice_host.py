"""Exercise the trusted host with real ASGI WebSocket framing and no provider calls."""
import asyncio
import base64
import json
import logging
import sys
from contextlib import asynccontextmanager
from functools import cache
from itertools import cycle
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.agents.voice_booking_graph import FinalTurn, Presentation, VoiceBookingGraph, VoiceReply
from src.gsm import voice as gsm_voice
from src.gsm.auth import GsmError
from src.services.voice_booking import host as voice_host
from src.services.voice_booking.audio import SileroStream
from src.services.voice_booking.contracts import AudioReply, ServiceError, SttResult
from src.services.voice_booking.host import DESTINATION_OPENING_PROMPT, OPENING_PROMPT, VoiceHost, _Response, _VoiceCall
from src.services.voice_booking.voice_pcm import pcm_to_wav, wav_to_pcm
from tests.test_api.test_voice_booking_graph import Replay, booking_meaning

ORIGIN = 'http://localhost:5173'


@pytest.mark.asyncio
async def test_human_relay_drops_a_compressed_burst_and_keeps_wire_indices_contiguous(monkeypatch):
    room = voice_host._HumanRoom(Mock())
    sender = voice_host._HumanSocket(room, SimpleNamespace(role='CUSTOMER', epoch=3), Mock(), Mock())
    receiver = SimpleNamespace(ticket=SimpleNamespace(role='OPERATOR', epoch=3), send=AsyncMock())
    room.participants = {'CUSTOMER': sender, 'OPERATOR': receiver}
    room.generation = str(uuid4())

    @asynccontextmanager
    async def authorized(*_):
        yield

    monkeypatch.setattr(room, 'authorized', authorized)
    clock = SimpleNamespace(monotonic=lambda: sender.forward_at)
    monkeypatch.setattr(voice_host, 'time', clock)
    turn = dict(turn_id=str(uuid4()), relay_generation=room.generation)
    await room.handle(sender, 'client.audio.start', turn, sender.forward_at)
    pcm = base64.b64encode(bytes(640)).decode()
    burst = voice_host.RELAY_BURST + 12
    for index in range(burst):
        await room.handle(sender, 'client.audio.append', {**turn, 'chunk_index': index, 'pcm_s16le_base64': pcm}, sender.forward_at)
    assert sender.turn.next_input == burst
    assert sender.turn.next_output == voice_host.RELAY_BURST

    next_at = sender.forward_at + .02
    clock.monotonic = lambda: next_at
    await room.handle(sender, 'client.audio.append', {**turn, 'chunk_index': burst, 'pcm_s16le_base64': pcm},
                      next_at, within_budget=False)
    assert sender.turn.next_output == voice_host.RELAY_BURST

    @asynccontextmanager
    async def slow_authorization(*_):
        clock.monotonic = lambda: next_at + voice_host.RELAY_MAX_QUEUE_AGE + .01
        yield

    monkeypatch.setattr(room, 'authorized', slow_authorization)
    await room.handle(sender, 'client.audio.append', {**turn, 'chunk_index': burst + 1, 'pcm_s16le_base64': pcm}, next_at)
    assert sender.turn.next_output == voice_host.RELAY_BURST

    monkeypatch.setattr(room, 'authorized', authorized)
    recovered_at = clock.monotonic() + .02
    clock.monotonic = lambda: recovered_at
    await room.handle(sender, 'client.audio.append', {**turn, 'chunk_index': burst + 2, 'pcm_s16le_base64': pcm}, recovered_at)
    await room.handle(sender, 'client.audio.commit', {**turn, 'last_chunk_index': burst + 2}, recovered_at)
    frames = [call.kwargs['chunk_index'] for call in receiver.send.call_args_list if call.args[0] == 'audio.chunk']
    assert frames == list(range(voice_host.RELAY_BURST + 1))
    assert receiver.send.call_args.kwargs['last_chunk_index'] == frames[-1]


def test_human_relay_tolerates_repeated_scheduler_pauses_without_forwarding_stale_pcm(monkeypatch):
    clock = SimpleNamespace(monotonic=lambda: 0.)
    monkeypatch.setattr(voice_host, 'time', clock)
    sender = voice_host._HumanSocket(Mock(), SimpleNamespace(role='OPERATOR'), Mock(), Mock())
    tick = 0
    pauses = cycle((65, 37, 42, 21, 88, 46, 125))
    while tick < 3000:
        for _ in range(10):
            tick += 1
            now = tick * .02
            clock.monotonic = lambda: now
            sender.admit_frame(now)
            assert sender.should_forward_frame(now)

        prefetched_at = now
        sender.admit_frame(prefetched_at)
        burst = next(pauses)
        tick += burst
        now = tick * .02
        assert not sender.should_forward_frame(prefetched_at)
        forwarded = 0
        for _ in range(burst - 1):
            sender.admit_frame(now)
            forwarded += sender.should_forward_frame(now)
        assert 0 < forwarded <= min(burst - 1, voice_host.RELAY_BURST)


def test_human_relay_sheds_a_compressed_burst_without_resetting_the_connection():
    sender = voice_host._HumanSocket(Mock(), SimpleNamespace(role='OPERATOR'), Mock(), Mock())
    started = sender.ingress_at
    steady_frames = 451
    for index in range(steady_frames):
        sender.admit_frame(started + index / 50)
    now = started + (steady_frames + 165) / 50
    admitted = [sender.admit_frame(now) for _ in range(165)]
    assert admitted == [True] * voice_host.RELAY_INGRESS_BURST + [False] * 15
    assert len(sender.ingress_frames) == 616
    assert sender.admit_frame(now + .02)


def test_human_relay_still_closes_when_a_flood_exhausts_the_rolling_window():
    sender = voice_host._HumanSocket(Mock(), SimpleNamespace(role='OPERATOR'), Mock(), Mock())
    now = sender.ingress_at
    for _ in range(voice_host.RELAY_INGRESS_WINDOW_FRAMES):
        sender.admit_frame(now)
    with pytest.raises(ValueError, match='Excess relay frames'):
        sender.admit_frame(now)


def test_human_relay_rejects_sustained_input_above_forwarding_rate():
    sender = voice_host._HumanSocket(Mock(), SimpleNamespace(role='OPERATOR'), Mock(), Mock())
    started = sender.ingress_at
    with pytest.raises(ValueError, match='Excess relay frames'):
        for index in range(1200):
            sender.admit_frame(started + index / 75)
    assert len(sender.ingress_frames) == voice_host.RELAY_INGRESS_WINDOW_FRAMES
    assert sender.ingress_credit >= 1  # the long window, not compressed delivery, rejects it


def test_human_relay_admits_the_review_trace_with_multiple_compressed_deliveries():
    sender = voice_host._HumanSocket(Mock(), SimpleNamespace(role='CUSTOMER'), Mock(), Mock())
    started = sender.ingress_at
    pauses = ((.20, 1.50), (4.20, 5.50), (7.60, 9.35), (12.00, 13.10))
    for index in range(800):
        capture = index / 50
        received = next((end for begin, end in pauses if begin <= capture < end), capture)
        sender.admit_frame(started + received)
    assert len(sender.ingress_frames) >= 749


@pytest.mark.asyncio
async def test_streaming_tts_sends_complete_frames_before_synthesis_finishes():
    first_sent = asyncio.Event()

    async def stream(_text):
        yield bytes(641)
        await first_sent.wait()
        yield bytes(639)

    async def send(event):
        if event['type'] == 'server.audio.chunk':
            first_sent.set()

    voice = VoiceHost(Mock(), Mock(), None, SimpleNamespace(stream_pcm=stream, streaming_enabled=True), origins={ORIGIN})
    socket = SimpleNamespace(send_json=AsyncMock(side_effect=send))
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), socket)
    call.response = _Response(uuid4(), 0, VoiceReply('Lời đáp mẫu'))
    await asyncio.wait_for(call.play(call.response), 1)

    events = [sent.args[0] for sent in socket.send_json.await_args_list]
    frames = [event['payload'] for event in events if event['type'] == 'server.audio.chunk']
    assert [frame['chunk_index'] for frame in frames] == [0, 1]
    assert all(len(base64.b64decode(frame['pcm_s16le_base64'])) == 640 for frame in frames)
    assert events[-1]['type'] == 'server.response.finished'
    assert events[-1]['payload']['last_chunk_index'] == 1


def test_voice_host_and_graph_share_the_same_turn_types():
    from src.agents import voice_booking_graph as graph
    from src.services.voice_booking import gsm_backend, gsm_turns

    for name in ('FinalTurn', 'Presentation', 'VoiceReply', 'VoiceScope'):
        assert getattr(graph, name) is getattr(gsm_turns, name)
    assert voice_host.FinalTurn is gsm_backend.FinalTurn is gsm_turns.FinalTurn
    assert voice_host.VoiceReply is gsm_turns.VoiceReply
    turn = gsm_turns.FinalTurn(uuid4(), uuid4(), 0, uuid4(), 'customer text')
    assert 'customer text' not in repr(turn)


@pytest.mark.asyncio
@pytest.mark.parametrize('live_captions', [False, True])
async def test_tts_caption_is_transient_and_opt_in(live_captions):
    tts = Mock(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(640)).wav)))
    voice = VoiceHost(Mock(), Mock(), None, tts, origins={ORIGIN})
    socket = SimpleNamespace(send_json=AsyncMock())
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), socket)
    call.live_captions = live_captions
    call.response = _Response(uuid4(), 0, VoiceReply(
        'Đón tại 7PG7XWWR+23MJ, Xã Gia Lâm,Thành phố Hà Nội; đến 21.0356, 105.8321. '
        'Giữ số nhà 12/3 Đường 3/2 và tên C++.'
    ))

    await call.play(call.response)

    spoken = (
        'Đón tại Xã Gia Lâm, Thành phố Hà Nội; đến Vị trí đã ghim. '
        'Giữ số nhà 12/3 Đường 3/2 và tên C++.'
    )
    tts.synthesize.assert_awaited_once_with(spoken)
    events = [sent.args[0] for sent in socket.send_json.await_args_list]
    captions = [event for event in events if event['type'] == 'server.transcript.caption']
    if live_captions:
        assert [event['type'] for event in events] == [
            'server.response.started', 'server.transcript.caption', 'server.audio.chunk', 'server.response.finished',
        ]
        assert captions[0]['payload'] == {'speaker': 'AGENT', 'text': spoken, 'audio_epoch': 0}
        assert 'seq' not in captions[0]
    else:
        assert not captions


@pytest.mark.asyncio
@pytest.mark.parametrize(('enabled', 'origin', 'url', 'role', 'expected'), [
    (True, 'https://pilot.example', 'wss://pilot.example/voice', 'CUSTOMER', True),
    (False, 'https://pilot.example', 'wss://pilot.example/voice', 'CUSTOMER', False),
    (True, 'https://other.example', 'wss://pilot.example/voice', 'CUSTOMER', False),
    (True, 'https://pilot.example', 'wss://other.example/voice', 'CUSTOMER', False),
    (True, 'https://pilot.example', 'ws://pilot.example/voice', 'CUSTOMER', False),
    (True, 'https://pilot.example', 'wss://pilot.example/voice', 'OPERATOR', False),
])
async def test_pilot_caption_requires_opt_in_and_authenticated_same_origin_wss(
        monkeypatch, enabled, origin, url, role, expected):
    from starlette.datastructures import URL

    call_id = uuid4()
    backend = Mock()
    backend.authenticate.return_value = SimpleNamespace(call_id=call_id, actor_id=uuid4(), role=role)
    monkeypatch.setattr(voice_host, '_receive', AsyncMock(return_value={
        'type': 'client.session.start', 'call_session_id': str(call_id), 'payload': {'ticket': 'ticket'},
    }))

    async def run(call):
        if call.live_captions:
            await call.send('transcript.caption', speaker='CUSTOMER', text='Nội dung thử', audio_epoch=0)

    monkeypatch.setattr(_VoiceCall, 'run', run)
    ws = SimpleNamespace(headers={'origin': origin}, url=URL(url), client=SimpleNamespace(host='192.0.2.1'),
                         accept=AsyncMock(), close=AsyncMock(), send_json=AsyncMock())
    voice = VoiceHost(backend, Mock(), None, None, origins={'https://pilot.example', 'https://other.example'},
                      pilot_caption_origin='https://pilot.example' if enabled else '')

    await voice.handle(ws)

    backend.authenticate.assert_called_once_with(call_id, 'ticket', origin)
    assert ws.send_json.await_count == int(expected)
    if expected:
        assert 'seq' not in ws.send_json.await_args.args[0]
    if role == 'OPERATOR':
        ws.close.assert_awaited_once_with(code=1008)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [
    ServiceError('TTS', 'local_quota'),
    ServiceError('TTS', 'provider_quota'),
    ServiceError('TTS', 'invalid_audio'),
    AudioReply(b'invalid audio fixture'),
    ServiceError('TTS', 'timeout'),
])
async def test_tts_failure_uses_existing_wire_without_audio_presentation(failure):
    events = []

    class Tts:
        async def synthesize(self, _text):
            if isinstance(failure, ServiceError):
                raise failure
            return failure

    class Socket:
        async def send_json(self, event):
            events.append(event)

    graph = Mock()
    call_id = uuid4()
    backend = Mock()

    def allow_text(ticket, revision, *, expected_audio_epoch, can_grant):
        assert (ticket.call_id, revision, expected_audio_epoch) == (call_id, 0, 0)
        assert can_grant()
        return True

    backend.allow_text.side_effect = allow_text
    backend.state.return_value = (
        dict(status='ACTIVE', context_revision=0, audio_epoch=0, last_event_seq=1,
             state_snapshot={'fallback': {'manual_input_allowed': True}}),
        [{'type': 'server.state.updated'}],
    )
    voice = VoiceHost(backend, graph, None, Tts(), origins={ORIGIN})
    call = _VoiceCall(voice, SimpleNamespace(call_id=call_id), Socket())
    turn = FinalTurn(uuid4(), call_id, 0, uuid4(), 'Mẫu kiểm thử')
    text = 'Bạn xác nhận điểm đón và điểm đến này chứ?'
    response = _Response(uuid4(), 0, VoiceReply(text, Presentation(0, {'purpose': 'ROUTE'})), turn=turn)
    call.response = response

    await call.play(response)
    assert [event['type'] for event in events] == ['server.response.started', 'server.error', 'server.state.updated']
    error = events[1]['payload']
    assert error['code'] == 'TTS_FAILED'
    assert error['recovery_action'] == 'RETURN_TO_CALL'
    assert set(error) == {'code', 'message', 'recovery_action', 'retryable', 'trace_id'}
    assert call.response is None and not call.closed
    assert call.manual_input_allowed
    backend.allow_text.assert_called_once()

    await call.acknowledge({'response_id': str(response.id), 'audio_epoch': 0, 'last_chunk_index': 0})
    graph.playback_finished.assert_not_called()
    assert call.receipt is None


@pytest.mark.asyncio
async def test_long_address_is_spoken_in_order_under_one_playback_id():
    text = ' '.join(['Đường Nguyễn Trãi, phường Thanh Xuân, thành phố Hà Nội.'] * 9)
    tts = Mock(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(640)).wav)))
    call = _VoiceCall(VoiceHost(Mock(), Mock(), None, tts, origins={ORIGIN}),
                      SimpleNamespace(call_id=uuid4()), SimpleNamespace(send_json=AsyncMock()))
    call.response = _Response(uuid4(), 0, VoiceReply(text))
    await call.play(call.response)
    phrases = [invocation.args[0] for invocation in tts.synthesize.await_args_list]
    assert len(phrases) > 1 and ' '.join(phrases) == text
    events = [invocation.args[0] for invocation in call.ws.send_json.await_args_list]
    assert [event['type'] for event in events].count('server.response.finished') == 1
    assert events[-1]['payload']['last_chunk_index'] == len(phrases) - 1


@pytest.mark.asyncio
async def test_final_tts_failure_ends_only_the_completed_booking():
    backend = Mock()
    backend.state.return_value = (dict(status='ENDED', audio_epoch=2, context_revision=3, last_event_seq=0), [])
    call = _VoiceCall(VoiceHost(backend, Mock(), None, None, origins={ORIGIN}),
                      SimpleNamespace(call_id=uuid4()), SimpleNamespace(send_json=AsyncMock()))
    booking_id = str(uuid4())
    call.response = _Response(uuid4(), 1, VoiceReply('Mã chuyến', completed_booking_id=booking_id))
    await call._report_tts_failure(call.response, 'timeout')
    backend.finish_booked_call.assert_called_once_with(call.ticket, 1, booking_id)
    backend.allow_text.assert_not_called()
    assert call.status == 'ENDED'


@pytest.mark.asyncio
async def test_stale_tts_failure_cannot_interrupt_a_replaced_response():
    started, fail = asyncio.Event(), asyncio.Event()
    events = []

    class Tts:
        async def synthesize(self, _text):
            started.set()
            await fail.wait()
            raise ServiceError('TTS', 'local_quota')

    class Socket:
        async def send_json(self, event):
            events.append(event)

    backend = Mock()
    call = _VoiceCall(VoiceHost(backend, None, None, Tts(), origins={ORIGIN}),
                      SimpleNamespace(call_id=uuid4()), Socket())
    response = _Response(uuid4(), 0, VoiceReply('Câu trả lời cũ'))
    replacement = _Response(uuid4(), 1, VoiceReply('Câu trả lời hiện tại'))
    call.response = response
    playing = asyncio.create_task(call.play(response))
    await asyncio.wait_for(started.wait(), timeout=2)
    async with call.send_lock:
        fail.set()
        await asyncio.sleep(0)
        call.response = replacement
    await playing

    assert [event['type'] for event in events] == ['server.response.started']
    assert call.response is replacement
    backend.allow_text.assert_not_called()


@pytest.mark.asyncio
async def test_tts_fallback_rechecks_socket_when_canonical_grant_obtains_lock():
    entered, lock_available = Event(), Event()
    backend = Mock()
    applied = Mock()

    def allow_text(_ticket, _revision, *, expected_audio_epoch, can_grant):
        entered.set()
        assert lock_available.wait(2)
        if can_grant():
            applied(expected_audio_epoch)
            return True
        return False

    backend.allow_text.side_effect = allow_text
    voice = VoiceHost(backend, None, None, None, origins={ORIGIN})
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), None)
    call.send = AsyncMock(return_value=True)
    call.response = _Response(uuid4(), 0, VoiceReply('Câu trả lời cũ'))
    reporting = asyncio.create_task(call._report_tts_failure(call.response))
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        call.closed = True
    finally:
        lock_available.set()
        await reporting
    applied.assert_not_called()
    backend.state.assert_not_called()


@pytest.mark.parametrize(('status', 'revision', 'epoch'), [
    ('ACTIVE', 3, 2), ('ACTIVE', 4, 1), ('HUMAN_ACTIVE', 4, 2),
])
def test_manual_fallback_checks_authority_under_call_row_lock(monkeypatch, status, revision, epoch):
    db, actor, call_id = object(), object(), uuid4()
    get_call = Mock(return_value={'status': status, 'context_revision': revision, 'audio_epoch': epoch})
    save, emit = Mock(), Mock()
    monkeypatch.setattr(gsm_voice, 'get_call', get_call)
    monkeypatch.setattr(gsm_voice, 'require_ws', Mock())
    monkeypatch.setattr(gsm_voice, 'save_call', save)
    monkeypatch.setattr(gsm_voice, 'emit_call_state', emit)
    with pytest.raises(GsmError):
        gsm_voice.allow_manual_input(db, actor, call_id, 4, expected_audio_epoch=2)
    get_call.assert_called_once_with(db, actor, call_id, lock=True)
    save.assert_not_called()
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_first_capture_loads_the_detector_off_the_socket_loop(monkeypatch):
    load_threads = []

    @cache
    def load():
        load_threads.append(get_ident())
        return SimpleNamespace(session=object())

    monkeypatch.setitem(sys.modules, 'faster_whisper.vad', SimpleNamespace(get_vad_model=load))
    voice = VoiceHost(None, None, None, None, origins={ORIGIN})
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), None)
    turn_id = str(uuid4())
    await call.audio('client.audio.start', {'turn_id': turn_id})
    assert call.capture.active_turn_id == turn_id
    assert len(load_threads) == 1
    assert load_threads[0] != get_ident()


@pytest.mark.asyncio
async def test_playback_pacing_does_not_accumulate_timer_overruns(monkeypatch):
    clock = 0.0
    frame_times = []
    frame_count = 80

    class Tts:
        async def synthesize(self, _text):
            return AudioReply(pcm_to_wav(bytes(640 * frame_count)).wav)

    async def coarse_sleep(seconds):
        nonlocal clock
        if seconds > 0:
            clock += max(.031, seconds)

    async def send(suffix, **_payload):
        if suffix == 'audio.chunk':
            frame_times.append(clock)
        return True

    voice = VoiceHost(None, None, None, Tts(), origins={ORIGIN})
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), None)
    call.send = send
    call.response = _Response(uuid4(), 0, VoiceReply('Câu hỏi thử.'))
    with monkeypatch.context() as patch:
        patch.setattr(voice_host.time, 'perf_counter', lambda: clock)
        patch.setattr(voice_host.asyncio, 'sleep', coarse_sleep)
        await call.play(call.response)
    assert len(frame_times) == frame_count
    assert frame_times[-1] <= (frame_count - 5) * .02 + .031


@pytest.mark.asyncio
async def test_turn_starting_during_playback_is_ignored_when_auto_barge_in_is_off():
    sent = []
    accepted = []
    voice = VoiceHost(None, None, None, None, origins={ORIGIN},
                      detector_factory=lambda: SileroStream(online=True, score=lambda _: .8))
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), None)
    playback = _Response(uuid4(), 0, VoiceReply('Tóm tắt tuyến'), last_index=0, started=True)
    call.response = playback

    async def send(suffix, **payload):
        sent.append((suffix, payload))
        return True

    call.send = send
    call.submit = lambda *utterance: accepted.append(utterance)
    pcm = base64.b64encode(bytes(640)).decode()

    async def start_speech():
        tid = str(uuid4())
        await call.audio('client.audio.start', {'turn_id': tid})
        for index in range(8):
            await call.audio('client.audio.append', {
                'turn_id': tid, 'chunk_index': index, 'pcm_s16le_base64': pcm,
            })
        return tid

    overlapping = await start_speech()
    assert call.response is playback
    await call.acknowledge({'response_id': str(playback.id), 'audio_epoch': 0, 'last_chunk_index': 0})
    await call.audio('client.audio.commit', {'turn_id': overlapping, 'last_chunk_index': 7})
    assert not accepted
    assert sent[-1][0] == 'error' and sent[-1][1]['code'] == 'WAIT_FOR_AGENT'
    clean = await start_speech()
    await call.audio('client.audio.commit', {'turn_id': clean, 'last_chunk_index': 7})
    assert len(accepted) == 1 and str(accepted[0][0]) == clean


@pytest.mark.asyncio
async def test_pre_audio_auto_barge_does_not_interrupt_or_accept_early_turn():
    started, release = asyncio.Event(), asyncio.Event()

    class SlowTts:
        async def synthesize(self, _text):
            started.set()
            await release.wait()
            return AudioReply(pcm_to_wav(bytes(640)).wav)

    voice = VoiceHost(None, None, None, SlowTts(), origins={ORIGIN}, auto_barge_in=True,
                      detector_factory=lambda: SileroStream(online=True, score=lambda _: .8))
    call = _VoiceCall(voice, SimpleNamespace(call_id=uuid4()), None)
    call.send, call.cancel, call.submit = AsyncMock(return_value=True), AsyncMock(), Mock()
    response = _Response(uuid4(), 0, VoiceReply('Bác xác nhận chuyến này không?'))
    call.response = response
    playing = asyncio.create_task(call.play(response))
    pcm = base64.b64encode(bytes(640)).decode()

    async def onset():
        tid = str(uuid4())
        await call.audio('client.audio.start', {'turn_id': tid})
        for index in range(8):
            await call.audio('client.audio.append', {
                'turn_id': tid, 'chunk_index': index, 'pcm_s16le_base64': pcm,
            })
        return tid

    await asyncio.wait_for(started.wait(), timeout=2)
    early = await onset()
    release.set()
    await asyncio.wait_for(playing, timeout=2)
    await call.audio('client.audio.commit', {'turn_id': early, 'last_chunk_index': 7})
    call.cancel.assert_not_awaited()
    call.submit.assert_not_called()
    assert response.first_pcm_sent and call.response is response

    await onset()
    call.cancel.assert_awaited_once()


@pytest.mark.asyncio
async def test_booking_readback_finishes_before_accepting_fresh_speech():
    second_frame, release = asyncio.Event(), asyncio.Event()
    sent = []
    backend = Mock()
    backend.claim_booking_readback.return_value = 'claimed'
    graph = Mock()
    graph.playback_finished.return_value = True
    tts = SimpleNamespace(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(1280)).wav)))
    voice = VoiceHost(backend, graph, None, tts, origins={ORIGIN}, auto_barge_in=True,
                      detector_factory=lambda: SileroStream(online=True, score=lambda _: .8))
    call_id, actor_id = uuid4(), uuid4()
    call = _VoiceCall(voice, SimpleNamespace(call_id=call_id, actor_id=actor_id), None)
    confirmation_id = str(uuid4())
    call.confirmation_id = confirmation_id
    turn = FinalTurn(actor_id, call_id, 0, uuid4(), 'Xe máy')
    presentation = Presentation(0, {
        'purpose': 'BOOKING', 'confirmation_request_id': confirmation_id, 'summary_hash': 'fixture-hash',
    })
    response = _Response(uuid4(), 0, VoiceReply('Bác xác nhận chuyến này không?', presentation), turn=turn)
    call.response = response
    call.cancel, call.submit = AsyncMock(), Mock()

    async def send(suffix, **payload):
        sent.append((suffix, payload))
        if suffix == 'audio.chunk' and payload['chunk_index'] == 1:
            second_frame.set()
            await release.wait()
        return True

    call.send = send
    pcm = base64.b64encode(bytes(640)).decode()

    async def start_speech():
        tid = str(uuid4())
        await call.audio('client.audio.start', {'turn_id': tid})
        for index in range(8):
            await call.audio('client.audio.append', {
                'turn_id': tid, 'chunk_index': index, 'pcm_s16le_base64': pcm,
            })
        return tid

    playing = asyncio.create_task(call.play(response))
    try:
        await asyncio.wait_for(second_frame.wait(), timeout=2)
        overlapping = await start_speech()
        call.cancel.assert_not_awaited()
        call.submit.assert_not_called()
    finally:
        release.set()
        await asyncio.wait_for(playing, timeout=2)

    await call.acknowledge({'response_id': str(response.id), 'audio_epoch': 0, 'last_chunk_index': 1})
    graph.playback_finished.assert_called_once_with(turn, response.id, presentation)
    await call.audio('client.audio.commit', {'turn_id': overlapping, 'last_chunk_index': 7})
    call.submit.assert_not_called()
    assert sent[-1][0] == 'error' and sent[-1][1]['code'] == 'WAIT_FOR_AGENT'

    fresh = await start_speech()
    await call.audio('client.audio.commit', {'turn_id': fresh, 'last_chunk_index': 7})
    call.submit.assert_called_once()
    assert str(call.submit.call_args.args[0]) == fresh
    assert call.submit.call_args.args[3] is True


@pytest.mark.asyncio
async def test_candidate_list_ack_requires_exact_drain_and_stays_outside_confirmation_wire():
    replay = Replay()
    replay.candidates["pickup"] = {"candidates": [
        {"candidate_id": str(uuid4()), "label": "Ga Hà Nội"},
        {"candidate_id": str(uuid4()), "label": "Ga Long Biên"},
    ]}
    graph = VoiceBookingGraph(
        lambda text, _context: {"intent": "BOOK", "evidence": text},
        replay, bind_tools=lambda _turn: replay.tool,
    )
    tts = Mock(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(640)).wav)))
    host = VoiceHost(Mock(), graph, None, tts, origins={ORIGIN})
    ticket = SimpleNamespace(actor_id=uuid4(), call_id=uuid4())
    socket = SimpleNamespace(send_json=AsyncMock())
    call = _VoiceCall(host, ticket, socket)
    turn = FinalTurn(ticket.actor_id, ticket.call_id, 0, uuid4(), "Đặt xe")
    reply = graph.run(turn)
    response = _Response(uuid4(), 0, reply, turn)
    call.response = response
    await call.play(response)

    good = {"response_id": str(response.id), "audio_epoch": 0, "last_chunk_index": 0}
    for invalid in ({"response_id": str(uuid4())}, {"audio_epoch": 1}, {"last_chunk_index": 1}):
        await call.acknowledge({**good, **invalid})
        assert call.response is response
        assert call.receipt is None
    await call.acknowledge(good)
    assert call.response is None
    assert call.receipt is not None
    assert replay.receipts == []
    assert {sent.args[0]["type"] for sent in socket.send_json.await_args_list} == {
        "server.response.started", "server.audio.chunk", "server.response.finished",
    }


@pytest.mark.asyncio
async def test_screen_booking_readback_is_once_per_binding_and_requires_matching_drain():
    confirmation_id = str(uuid4())
    claimed = set()
    backend = Mock()

    def state(*_args):
        return ({'status': 'ACTIVE', 'context_revision': 5, 'audio_epoch': 2, 'last_event_seq': 7,
                 'state_snapshot': {'current_confirmation_request_id': confirmation_id}}, [])

    def claim_booking_readback(_ticket, epoch, presentation, *, can_claim=None):
        assert epoch == 2 and presentation.revision == 5
        assert can_claim is not None and can_claim()
        current = presentation.binding['confirmation_request_id']
        if current in claimed:
            return 'already_claimed'
        claimed.add(current)
        return 'claimed'

    backend.state.side_effect = state
    backend.claim_booking_readback.side_effect = claim_booking_readback
    graph = Mock()
    graph.screen_booking_reply.side_effect = lambda scope, revision, current: VoiceReply(
        'Bác có đồng ý đặt chuyến này không?', Presentation(revision, {
            'purpose': 'BOOKING', 'confirmation_request_id': current, 'summary_hash': 'fixture-hash',
        }),
    )
    graph.screen_booking_playback_finished.return_value = True
    tts = SimpleNamespace(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(640)).wav)))
    host = VoiceHost(backend, graph, None, tts, origins={ORIGIN})
    ticket = SimpleNamespace(call_id=uuid4(), actor_id=uuid4(), role='CUSTOMER')

    def new_call():
        call = _VoiceCall(host, ticket, None)
        call.send = AsyncMock(return_value=True)
        return call

    call = new_call()
    await call.sync(ready=True)
    call.processing = call.epoch
    await call._observe_screen_booking()
    graph.screen_booking_reply.assert_not_called()
    call.processing = None
    await call._observe_screen_booking()
    response = call.response
    assert response is not None and response.turn is None
    await asyncio.gather(*call.tasks)
    assert response.last_index == 0
    await call.acknowledge({'response_id': str(response.id), 'audio_epoch': 2, 'last_chunk_index': 1})
    graph.screen_booking_playback_finished.assert_not_called()
    ack = {'response_id': str(response.id), 'audio_epoch': 2, 'last_chunk_index': 0}
    await call.acknowledge(ack)
    await call.acknowledge(ack)
    graph.screen_booking_playback_finished.assert_called_once_with(response.screen_booking_scope, response.id,
                                                                   response.reply.presentation)
    graph.playback_finished.assert_not_called()
    backend.final.assert_not_called()

    await call._observe_screen_booking()
    recovered = new_call()
    await recovered.sync(ready=True)
    await recovered._observe_screen_booking()
    assert recovered.response is None and tts.synthesize.await_count == 1
    graph.discard_screen_booking_offer.assert_called_once()

    confirmation_id = str(uuid4())
    await recovered.sync(ready=True)
    await recovered._observe_screen_booking()
    await asyncio.gather(*recovered.tasks)
    assert recovered.response is not None and tts.synthesize.await_count == 2
    stale = recovered.response
    recovered.confirmation_id = str(uuid4())
    await recovered.acknowledge({'response_id': str(stale.id), 'audio_epoch': 2, 'last_chunk_index': 0})
    graph.screen_booking_playback_finished.assert_called_once()


@pytest.mark.parametrize('opening_kind, use_cache', [('EMPTY', False), ('EMPTY', True), ('DEVICE_PICKUP', True)])
def test_new_call_gets_spoken_opening_before_audio_and_never_replays_it(opening_kind, use_cache):
    sid, actor_id = uuid4(), uuid4()
    custom_opening = 'Bác muốn đón ở đâu và đến đâu ạ?'
    opening = OPENING_PROMPT if use_cache else custom_opening
    expected_text = DESTINATION_OPENING_PROMPT if opening_kind == 'DEVICE_PICKUP' else opening
    spoken = []
    cached = []

    class Backend:
        claimed = False

        def authenticate(self, call_id, ticket, origin):
            assert (call_id, origin) == (sid, ORIGIN)
            return SimpleNamespace(call_id=sid, actor_id=actor_id, role='CUSTOMER')

        def state(self, ticket, cursor):
            return dict(status='ACTIVE', context_revision=0, audio_epoch=0,
                        last_event_seq=int(self.claimed)), []

        def claim_opening(self, ticket, epoch):
            first = not self.claimed
            self.claimed = True
            return (opening_kind, 0) if first else None

    class Graph:
        def close(self, call_id, *, reconnect_customer_id):
            assert (call_id, reconnect_customer_id) == (sid, actor_id)

    class Tts:
        async def synthesize(self, text):
            spoken.append(text)
            return AudioReply(pcm_to_wav(bytes(640)).wav)

    async def synthesize_opening(text):
        cached.append(text)
        return AudioReply(pcm_to_wav(bytes(640)).wav)

    app = FastAPI()
    host = VoiceHost(Backend(), Graph(), None, Tts(), origins={ORIGIN}, opening_prompt=opening,
                     opening_tts=synthesize_opening if use_cache else None)
    app.add_api_websocket_route('/api/v1/voice-stream', host.handle)

    def send(ws, name, **payload):
        ws.send_json(dict(version='1.0', type='client.' + name, event_id=str(uuid4()),
                          call_session_id=str(sid), payload=payload))

    with TestClient(app) as client:
        with client.websocket_connect('/api/v1/voice-stream', headers={'Origin': ORIGIN}) as ws:
            send(ws, 'session.start', ticket='a' * 32, resume_after_seq=0)
            assert [ws.receive_json()['type'] for _ in range(3)] == [
                'server.session.ready', 'server.response.started', 'server.audio.chunk',
            ]
            finished = ws.receive_json()
            assert finished['type'] == 'server.response.finished'
            # A greeting is not a presentation, so no consent is recorded on acknowledgement.
            send(ws, 'playback.finished', **finished['payload'])
            send(ws, 'ping', nonce='first')
            assert ws.receive_json()['type'] == 'server.pong'
        with client.websocket_connect('/api/v1/voice-stream', headers={'Origin': ORIGIN}) as ws:
            send(ws, 'session.start', ticket='b' * 32, resume_after_seq=0)
            assert ws.receive_json()['type'] == 'server.session.ready'
            send(ws, 'ping', nonce='reconnected')
            assert ws.receive_json()['type'] == 'server.pong'
    assert (spoken, cached) == (([], [expected_text]) if use_cache else ([expected_text], []))


def test_customer_final_is_bound_to_ticket_and_commit_is_processed_once(monkeypatch, caplog):
    monkeypatch.setenv('GSM_VOICE_TRACE', '1')
    caplog.set_level(logging.INFO, logger='uvicorn.error.gsm_voice_timing')
    sid, actor_id, turn_id = uuid4(), uuid4(), uuid4()
    turns = []
    stt_calls = []
    events = []

    class Backend:
        def authenticate(self, call_id, ticket, origin):
            assert (call_id, ticket, origin) == (sid, 'a' * 32, ORIGIN)
            return SimpleNamespace(call_id=sid, actor_id=actor_id, role='CUSTOMER')

        def state(self, ticket, cursor):
            journal = [] if cursor is None else events[cursor:]
            return dict(status='ACTIVE', context_revision=0, audio_epoch=0, last_event_seq=len(events)), journal

        def final(self, ticket, epoch, tid):
            assert epoch == 0
            assert tid == turn_id
            events.append(dict(version='1.0', type='server.transcript.final', event_id=str(uuid4()),
                               occurred_at='2026-11-21T00:00:00Z', call_session_id=str(sid), seq=1,
                               payload=dict(turn_id=str(tid), message_id=str(uuid4()), speaker='CUSTOMER',
                                            text_redacted='[redacted]', confidence=None)))
            return True

        def interrupt(self, ticket, epoch, response_id, reason):
            return None

    class Graph:
        def run(self, turn):
            turns.append(turn)
            return None

        def discard_playback(self, call_id):
            assert call_id == sid

        def close(self, call_id, *, reconnect_customer_id):
            assert (call_id, reconnect_customer_id) == (sid, actor_id)

    class Stt:
        async def transcribe(self, audio):
            stt_calls.append(audio)
            return SttResult('Đặt một chuyến', 'vi', .2, 1, 'double', 'double')

    app = FastAPI()
    host = VoiceHost(Backend(), Graph(), Stt(), None, origins={ORIGIN},
                     detector_factory=lambda: SileroStream(online=True, score=lambda _: .8))
    app.add_api_websocket_route('/api/v1/voice-stream', host.handle)
    with TestClient(app).websocket_connect('/api/v1/voice-stream?debug=1', headers={'Origin': ORIGIN}) as ws:
        def send(name, **payload):
            ws.send_json(dict(version='1.0', type='client.' + name, event_id=str(uuid4()),
                              call_session_id=str(sid), payload=payload))

        send('session.start', ticket='a' * 32, resume_after_seq=0)
        assert ws.receive_json()['type'] == 'server.session.ready'
        send('audio.start', turn_id=str(turn_id))
        for index in range(8):
            send('audio.append', turn_id=str(turn_id), chunk_index=index,
                 pcm_s16le_base64=base64.b64encode(bytes(640)).decode())
        assert ws.receive_json()['type'] == 'server.input.started'
        send('audio.commit', turn_id=str(turn_id), last_chunk_index=7)
        send('audio.commit', turn_id=str(turn_id), last_chunk_index=7)
        final = ws.receive_json()
        assert final['type'] == 'server.transcript.final'
        assert final['payload']['text_redacted'] == '[redacted]'
        send('ping', nonce='sync')
        assert ws.receive_json()['type'] == 'server.pong'
    assert len(stt_calls) == 1
    assert [(t.customer_id, t.call_id, t.turn_id, t.transcript) for t in turns] == [
        (actor_id, sid, turn_id, 'Đặt một chuyến')
    ]
    timings = [json.loads(record.getMessage().removeprefix('GSM_VOICE_TRACE ')) for record in caplog.records
               if record.name == 'uvicorn.error.gsm_voice_timing']
    stt = next(event for event in timings if event['stage'] == 'voice.stt')
    assert stt['call_id'] == str(sid) and stt['turn_id'] == str(turn_id) and stt['ok']
    assert set(stt) == {'stage', 'at_unix_ms', 'call_id', 'turn_id', 'elapsed_ms', 'ok'}
    assert 'Đặt một chuyến' not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(('delay_frames', 'empty_first'), [(0, False), (178, True)])
async def test_explicit_commit_recognizes_quiet_audio_after_route_playback(delay_frames, empty_first):
    ticket = SimpleNamespace(actor_id=uuid4(), call_id=uuid4(), role='CUSTOMER')
    replay = Replay()
    request = 'Từ Công viên Thống Nhất đến Hồ Gươm'
    interpretations = {
        request: dict(intent='BOOK', pickup='Công viên Thống Nhất', dropoff='Hồ Gươm', **booking_meaning()),
        'Đúng rồi': dict(action='CONFIRM', **booking_meaning('AFFIRM', 'ROUTE', 'Đúng rồi')),
    }
    graph = VoiceBookingGraph(lambda text, _: {'evidence': text, **interpretations[text]}, replay,
                              bind_tools=lambda _: replay.tool)
    backend = Mock()
    backend.state.side_effect = lambda *_: ({**replay.tool('read_call', {}), 'last_event_seq': 0}, [])
    backend.final.return_value = True
    stt_pcm, spoken = [], []

    class Stt:
        async def transcribe(self, audio):
            stt_pcm.append(wav_to_pcm(audio.wav))
            text = '' if empty_first and len(stt_pcm) == 1 else 'Đúng rồi'
            return SttResult(text, 'vi', 1.96, 1, 'double', 'double')

    class Tts:
        async def synthesize(self, text):
            spoken.append(text)
            return AudioReply(pcm_to_wav(bytes(640)).wav)

    host = VoiceHost(backend, graph, Stt(), Tts(), origins={ORIGIN},
                     detector_factory=lambda: SileroStream(online=True, score=lambda _: .05))
    call = _VoiceCall(host, ticket, SimpleNamespace(send_json=AsyncMock()))
    prompt_turn = FinalTurn(ticket.actor_id, ticket.call_id, 0, uuid4(), request)
    prompt = graph.run(prompt_turn)
    assert prompt.presentation.binding['purpose'] == 'ROUTE'
    await call.sync()
    call._start_response(prompt, prompt_turn)
    await asyncio.gather(*call.tasks)

    turn_id = str(uuid4())
    await call.handle('client.audio.start', {'turn_id': turn_id})

    async def append_frames(frame, indices):
        encoded = base64.b64encode(frame).decode()
        for index in indices:
            await call.handle('client.audio.append', {
                'turn_id': turn_id, 'chunk_index': index, 'pcm_s16le_base64': encoded,
            })

    await append_frames(b'\x02\x00' * 320, range(10))
    finished = call.ws.send_json.await_args.args[0]
    assert finished['type'] == 'server.response.finished'
    await call.handle('client.playback.finished', finished['payload'])
    assert len(replay.receipts) == 1

    quiet_frame = b'\x04\x00\xfc\xff' * 160
    await append_frames(quiet_frame, range(10, 108))
    await append_frames(bytes(640), range(108, 108 + delay_frames))
    await call.handle('client.audio.commit', {'turn_id': turn_id, 'last_chunk_index': 107 + delay_frames})
    while call.tasks:
        await asyncio.wait_for(asyncio.gather(*call.tasks), timeout=2)

    assert stt_pcm == [quiet_frame * 98 + bytes(640 * delay_frames)]
    if empty_first:
        assert not replay.route_confirmed
        assert call.receipt and call.ws.send_json.await_args.args[0]['payload']['code'] == 'REPEAT_CONFIRMATION'
        turn_id = str(uuid4())
        await call.handle('client.audio.start', {'turn_id': turn_id})
        await append_frames(quiet_frame, range(16))
        await call.handle('client.audio.commit', {'turn_id': turn_id, 'last_chunk_index': 15})
        await asyncio.gather(*call.tasks)
        while call.tasks:
            await asyncio.wait_for(asyncio.gather(*call.tasks), timeout=2)
        assert stt_pcm[-1] == quiet_frame * 16
    assert replay.route_confirmed and replay.quote_active and not replay.bookings
    assert 'Xe máy' in spoken[-1] and 'chọn' in spoken[-1]


@pytest.mark.asyncio
async def test_context_edit_while_graph_returns_drops_old_summary():
    ticket = SimpleNamespace(actor_id=uuid4(), call_id=uuid4(), role='CUSTOMER')

    class Backend:
        revision = 2

        def final(self, *_args):
            return True

        def state(self, *_args):
            return dict(status='ACTIVE', context_revision=self.revision, audio_epoch=0, last_event_seq=0), []

    backend = Backend()

    class Graph:
        def discard_playback(self, _call_id):
            pass

        def run(self, _turn):
            backend.revision = 3
            return VoiceReply('Tóm tắt tuyến cũ', Presentation(2, {'purpose': 'ROUTE'}))

    host = VoiceHost(backend, Graph(), None, None, origins={ORIGIN})
    call = _VoiceCall(host, ticket, None)
    await call.process((uuid4(), 0, None, 'Đọc lại', False))
    assert call.revision == 3
    assert call.response is None
    assert not call.tasks
