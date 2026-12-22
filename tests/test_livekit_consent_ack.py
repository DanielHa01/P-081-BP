"""The RTC media drain must not authorize a booking presentation."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.gsm import livekit_api, livekit_sessions, voice
from src.gsm.auth import GsmError
from src.services.voice_booking import livekit_turn


@pytest.mark.parametrize('case', [
    'valid', 'disabled', 'before_drain', 'wrong_actor', 'wrong_response', 'wrong_epoch',
    'wrong_revision', 'wrong_offer', 'wrong_final_frame', 'wrong_playback', 'early', 'expired', 'replay',
])
def test_browser_ack_binding(monkeypatch, case):
    actor, response_id = uuid4(), uuid4()
    playback = {
        'response_id': str(response_id), 'playback_id': str(uuid4()), 'audio_epoch': 2,
        'context_revision': 3, 'confirmation_request_id': str(uuid4()),
    }
    message = {**playback, 'last_chunk_index': 49}
    call = livekit_turn.LiveKitCall.__new__(livekit_turn.LiveKitCall)
    call.consent_enabled = case != 'disabled'
    call.browser_ack_busy = case == 'replay'
    call.closed = False
    call.status = 'ACTIVE'
    call.ordinal = 1
    call.ticket = SimpleNamespace(call_id=uuid4(), actor_id=actor)
    call.response = SimpleNamespace(id=response_id, turn_id=uuid4(), last_index=49)
    call.ws = SimpleNamespace(playback=playback, finished_at=100.0)
    call.drained_response = None if case == 'before_drain' else response_id
    call.capture = SimpleNamespace(discard=lambda: None)
    call.sync = AsyncMock()
    call._apply_browser_ack = AsyncMock()
    instant = 100.5 if case == 'early' else 191 if case == 'expired' else 102
    monkeypatch.setattr(livekit_turn, 'time', SimpleNamespace(monotonic=lambda: instant))
    changed_fields = {
        'wrong_response': ('response_id', str(uuid4())),
        'wrong_epoch': ('audio_epoch', 1),
        'wrong_revision': ('context_revision', 2),
        'wrong_offer': ('confirmation_request_id', str(uuid4())),
        'wrong_final_frame': ('last_chunk_index', 48),
        'wrong_playback': ('playback_id', str(uuid4())),
    }
    if case in changed_fields:
        field, value = changed_fields[case]
        message[field] = value
    if case == 'valid':
        asyncio.run(call.browser_ack(actor, message))
        call._apply_browser_ack.assert_awaited_once_with(call.response, message)
    else:
        with pytest.raises(GsmError):
            asyncio.run(call.browser_ack(uuid4() if case == 'wrong_actor' else actor, message))
        call._apply_browser_ack.assert_not_awaited()


def test_playback_endpoint_disabled_without_production_transport_opt_in(monkeypatch):
    monkeypatch.setattr(livekit_sessions, 'get_settings', lambda: SimpleNamespace(
        app_env='production', livekit_production_enabled=False, gsm_livekit_enabled=False,
        gsm_livekit_pipeline_qa=False, gsm_livekit_consent_qa=False,
    ))
    app = FastAPI()
    app.include_router(livekit_api.router)
    response = TestClient(app).post(f'/calls/{uuid4()}/livekit/playback-finished', json={
        'response_id': str(uuid4()), 'playback_id': str(uuid4()), 'session_id': str(uuid4()),
        'audio_epoch': 1, 'context_revision': 3, 'last_chunk_index': 49, 'confirmation_request_id': str(uuid4()),
    })
    assert response.status_code == 404


def test_rtc_proof_rejects_presentation_from_another_generation(monkeypatch):
    scope, other = uuid4(), uuid4()
    monkeypatch.setattr(voice, 'require_rtc_consent', lambda _db, _call, session: session == scope)
    call = dict(id=uuid4(), status='ACTIVE', context_revision=3, audio_epoch=2)
    binding = {'purpose': 'BOOKING', 'confirmation_request_id': str(uuid4()), 'summary_hash': 'hash'}
    records = iter([
        {'id': uuid4(), 'seq': 1, 'payload_redacted': {
            **binding, 'channel': 'AUDIO', 'completed': True, 'response_id': str(uuid4()), 'rtc_session_id': str(other),
        }},
        {'seq': 2},
    ])
    monkeypatch.setattr(voice, 'row', lambda *_args: next(records))
    token = voice.rtc_consent_session.set(scope)
    try:
        with pytest.raises(GsmError):
            voice.verify_voice_proof(None, call, {
                'call_session_id': str(call['id']), 'expected_context_revision': 3, 'audio_epoch': 2,
                'presentation_event_id': str(uuid4()), 'customer_final_event_id': str(uuid4()),
            }, binding)
    finally:
        voice.rtc_consent_session.reset(token)


@pytest.mark.parametrize('native', [False, True])
def test_booking_proof_cannot_cross_native_and_legacy_rtc(native, monkeypatch):
    scope = uuid4()
    monkeypatch.setattr(voice, 'native_booking_enabled', lambda: native)
    monkeypatch.setattr(voice, 'require_native_graph_owner', lambda *_args: None)
    monkeypatch.setattr(voice, 'require_rtc_consent', lambda *_args: None)
    call = dict(id=uuid4(), status='ACTIVE', context_revision=3, audio_epoch=2)
    binding = {'purpose': 'BOOKING', 'confirmation_request_id': str(uuid4()), 'summary_hash': 'hash'}
    presented, final = uuid4(), uuid4()
    payload = {**binding, 'channel': 'AUDIO', 'completed': True, 'response_id': str(uuid4()), 'rtc_session_id': str(scope)}
    if not native:
        payload.update(playback_source='NATIVE_RTC', playback_id=str(uuid4()), speech_generation=1, frames=8)
    records = iter([
        {'id': presented, 'seq': 1, 'payload_redacted': payload},
        {'id': final, 'seq': 2, 'payload_redacted': {}},
    ])
    monkeypatch.setattr(voice, 'row', lambda *_args: next(records))
    owner = voice.native_route_session if native else voice.rtc_consent_session
    token = owner.set(scope)
    try:
        with pytest.raises(GsmError):
            voice.verify_voice_proof(None, call, {
                'call_session_id': str(call['id']), 'expected_context_revision': 3, 'audio_epoch': 2,
                'presentation_event_id': str(presented), 'customer_final_event_id': str(final),
            }, binding)
    finally:
        owner.reset(token)
