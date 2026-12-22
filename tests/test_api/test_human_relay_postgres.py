"""Exercise both voice sockets with the real PostgreSQL authorization path."""

import base64
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import uvicorn
from fastapi import FastAPI
from psycopg import OperationalError
from psycopg.types.json import Jsonb
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.config import get_settings
from src.gsm import livekit_sessions
from src.gsm.auth import GsmError
from src.gsm.db import connect
from src.gsm.livekit_api import WorkerScope, worker_state
from src.gsm.tickets import Ticket
from src.services.voice_booking import host as voice_host
from src.services.voice_booking.host import PATH, GsmVoiceStore, VoiceHost
from tests.test_api.test_gsm_maps_postgres import maps as maps_fixture
from tests.test_api.test_gsm_postgres import CUSTOMER, OPERATOR, create_call, login, post
from tests.test_api.test_gsm_postgres import client as postgres_client
from tests.test_api.test_voice_host_postgres import ORIGIN, _server_port

client = postgres_client
maps = maps_fixture


def _invite(client, operator, handoff):
    response = post(client, f'/operator/handoffs/{handoff}/voice-invitations', operator)
    assert response.status_code == 200
    return response.json()['data']['invitation_id']


def _answer(client, customer, handoff, invitation, status):
    response = post(client, f'/handoffs/{handoff}/voice-invitations/answer', customer,
                    {'invitation_id': invitation, 'status': status})
    assert response.status_code == 200


@pytest.mark.parametrize('outcome', ['RESUME_AGENT', 'END_CALL'])
def test_livekit_same_call_human_handoff(client, maps, monkeypatch, outcome):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    settings = get_settings()
    origin = 'https://relay.example.test'
    for key, value in {
        'app_env': 'production', 'gsm_release_voice_mode': 'FULL',
        'gsm_manual_input_policy': 'NONVOICE_PILOT', 'gsm_livekit_enabled': True,
        'gsm_livekit_api_key': 'fixture', 'gsm_livekit_api_secret': type(settings.gsm_livekit_api_secret)(str(uuid4())),
        'gsm_livekit_url': 'wss://relay.example.test/', 'gsm_livekit_api_url': 'http://livekit:7880',
        'gsm_web_session_origins': origin, 'gsm_voice_ws_url': 'wss://relay.example.test' + PATH,
        'cors_origins': origin,
    }.items():
        monkeypatch.setattr(settings, key, value)
    dispatches = []

    def dispatch(owner):
        dispatches.append(owner['owner_id'])
        return 'fixture-dispatch'

    monkeypatch.setattr(livekit_sessions, 'media_port', lambda: SimpleNamespace(dispatch=dispatch))
    host = VoiceHost(GsmVoiceStore(), None, None, None, origins={origin})
    monkeypatch.setattr(client.app.state, 'voice_host', host, raising=False)
    call = create_call(client, customer, 'LIVE')
    path = f'/calls/{call}'

    def snapshot():
        response = client.get('/api/v1' + path, headers=customer)
        assert response.status_code == 200
        return response.json()['data']

    def join(state, request_id):
        return client.post('/api/v1' + path + '/livekit/join', headers=customer, json={
            'request_id': str(request_id), 'expected_context_revision': state['context_revision'],
            'expected_audio_epoch': state['audio_epoch'],
        })

    def ticket(actor):
        return post(client, path + '/stream-tickets', actor)

    candidates = post(client, path + '/address-candidates', customer, {
        'slot': 'PICKUP', 'query': 'Hồ Gươm', 'expected_context_revision': 0,
    })
    assert candidates.status_code == 200, candidates.text
    pickup = candidates.json()['data']['candidates'][0]
    assert post(client, path + '/route-draft', customer, {
        'slot': 'PICKUP', 'candidate_id': pickup['candidate_id'], 'expected_context_revision': 1,
    }).status_code == 200
    session_id = uuid4()
    first = join(snapshot(), session_id)
    assert first.status_code == 200, first.text
    live = first.json()['data']
    scope = WorkerScope(session_id=session_id, room_name=live['room_name'], dispatch_id=live['dispatch_id'],
                        participant_identity=live['participant_identity'])
    worker_state(UUID(call), scope)
    assert ticket(customer).status_code == 409

    before = snapshot()
    request = {'reason_code': 'CUSTOMER_REQUEST', 'expected_context_revision': before['context_revision']}
    key = str(uuid4())
    waiting = post(client, path + '/handoffs', customer, request, key=key)
    assert waiting.status_code == 201, waiting.text
    assert post(client, path + '/handoffs', customer, request, key=key).json() == waiting.json()
    handoff = waiting.json()['data']['handoff_request_id']
    assert ticket(customer).status_code == 409
    with pytest.raises(GsmError, match='Refresh the call'):
        worker_state(UUID(call), scope)
    assert post(client, f'/operator/handoffs/{handoff}/claim', operator).status_code == 200
    assert join(snapshot(), uuid4()).status_code == 409
    declined = _invite(client, operator, handoff)
    assert ticket(customer).status_code == ticket(operator).status_code == 409
    _answer(client, customer, handoff, declined, 'DECLINED')
    assert ticket(customer).status_code == ticket(operator).status_code == 409
    accepted = _invite(client, operator, handoff)
    assert accepted != declined and _invite(client, operator, handoff) == accepted
    _answer(client, customer, handoff, accepted, 'ACCEPTED')
    _answer(client, customer, handoff, accepted, 'ACCEPTED')
    customer_ticket, operator_ticket, unused_ticket = ticket(customer), ticket(operator), ticket(customer)
    for issued in (customer_ticket, operator_ticket, unused_ticket):
        assert issued.status_code in (200, 201), issued.text
    human = snapshot()
    assert human['audio_epoch'] == before['audio_epoch'] + 2
    with connect() as db:
        stored_call = db.execute('SELECT id FROM call_sessions WHERE id=%s', (call,)).fetchone()
        with pytest.raises(GsmError, match='Refresh the call'):
            livekit_sessions.require_ws(db, stored_call)
        owner = livekit_sessions.owner_for(db, stored_call)
        assert owner['owner_id'] == session_id and not owner['active']
        assert db.execute('SELECT room_name FROM voice_room_cleanup WHERE room_name=%s', (scope.room_name,)).fetchone()

    app = FastAPI()
    app.add_api_websocket_route(PATH, host.handle)

    def send(socket, kind, **payload):
        socket.send_json(dict(version='1.0', type=f'client.{kind}', event_id=str(uuid4()),
                              call_session_id=call, payload=payload))

    def start(socket, issued):
        send(socket, 'session.start', ticket=issued.json()['data']['ticket'], resume_after_seq=0)

    with TestClient(app) as ws_client:
        def socket():
            return ws_client.websocket_connect(PATH, headers={'Origin': origin})

        with socket() as guest, socket() as agent:
            start(guest, customer_ticket)
            assert guest.receive_json()['payload']['controller'] == 'HUMAN'
            start(agent, operator_ticket)
            assert agent.receive_json()['payload']['controller'] == 'HUMAN'
            generation = guest.receive_json()['payload']['relay_generation']
            assert agent.receive_json()['payload']['relay_generation'] == generation
            frame = base64.b64encode(bytes(640)).decode()
            for sender, receiver in ((guest, agent), (agent, guest)):
                turn = str(uuid4())
                send(sender, 'audio.start', turn_id=turn, relay_generation=generation)
                send(sender, 'audio.append', turn_id=turn, relay_generation=generation,
                     chunk_index=0, pcm_s16le_base64=frame)
                assert receiver.receive_json()['payload']['kind'] == 'HUMAN_AUDIO'
                assert receiver.receive_json()['payload']['pcm_s16le_base64'] == frame
                send(sender, 'audio.commit', turn_id=turn, relay_generation=generation, last_chunk_index=0)
                assert receiver.receive_json()['type'] == 'server.response.finished'
            with socket() as replay:
                start(replay, customer_ticket)
                with pytest.raises(WebSocketDisconnect):
                    replay.receive_json()
            resolved = post(client, f'/operator/handoffs/{handoff}/resolve', operator,
                            {'outcome': outcome, 'resolution_note': ''})
            assert resolved.status_code == 200, resolved.text
            send(guest, 'audio.start', turn_id=str(uuid4()), relay_generation=generation)
            with pytest.raises(WebSocketDisconnect):
                guest.receive_json()
            with socket() as stale:
                start(stale, unused_ticket)
                with pytest.raises(WebSocketDisconnect):
                    stale.receive_json()

    after = snapshot()
    assert after['call_session_id'] == call
    assert after['context_revision'] == before['context_revision']
    assert after['state_snapshot']['route'] == before['state_snapshot']['route']
    assert after['audio_epoch'] == human['audio_epoch'] + 1
    assert ticket(customer).status_code == 409
    assert join(after, session_id).status_code == 409
    if outcome == 'RESUME_AGENT':
        assert after['status'] == 'ACTIVE'
        resumed_id = uuid4()
        resumed = join(after, resumed_id)
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()['data']['generation'] == live['generation'] + 1
        assert resumed.json()['data']['audio_epoch'] == after['audio_epoch'] + 1
        assert dispatches == [session_id, resumed_id]
    else:
        assert after['status'] == 'ENDED'
        assert join(after, uuid4()).status_code == 409
        assert dispatches == [session_id]


@pytest.mark.parametrize("profile", ["VOICE_FIRST", "LOCAL_RELAY", "FULL", "HUMAN_ONLY"])
def test_accepted_pair_duplex_and_reconnect(client, monkeypatch, profile):
    settings = get_settings()
    release = profile in {'FULL', 'HUMAN_ONLY'}
    origin = "https://release.example.test" if release else ORIGIN
    endpoint = ("wss://release.example.test" if release else "ws://127.0.0.1:58082") + PATH
    monkeypatch.setattr(settings, 'gsm_voice_ws_url', endpoint)
    monkeypatch.setattr(settings, 'cors_origins', origin)
    if profile != 'VOICE_FIRST':
        monkeypatch.setattr(settings, 'gsm_manual_input_policy', 'NONVOICE_PILOT')
    if release:
        monkeypatch.setattr(settings, 'gsm_release_voice_mode', profile)
    if profile == 'LOCAL_RELAY':
        monkeypatch.setattr(settings, 'gsm_human_relay_enabled', True)
    host = VoiceHost(GsmVoiceStore(), None, None, None, origins={origin}, human_only=profile != 'FULL')
    monkeypatch.setattr(client.app.state, 'voice_host', host, raising=False)
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call = create_call(client, customer, 'LIVE')

    def ticket(actor):
        return post(client, f'/calls/{call}/stream-tickets', actor)

    if profile in {'LOCAL_RELAY', 'HUMAN_ONLY'}:
        assert ticket(customer).status_code == 503
    if profile == 'FULL':
        assert ticket(customer).json()['data']['websocket_url'] == endpoint
    waiting = post(client, f'/calls/{call}/handoffs', customer, {
        'reason_code': 'CUSTOMER_REQUEST', 'expected_context_revision': 0,
    })
    assert waiting.status_code == 201
    handoff = waiting.json()['data']['handoff_request_id']
    assert post(client, f'/operator/handoffs/{handoff}/claim', operator).status_code == 200

    assert ticket(customer).status_code == ticket(operator).status_code == 409
    pending = _invite(client, operator, handoff)
    assert ticket(customer).status_code == ticket(operator).status_code == 409
    _answer(client, customer, handoff, pending, 'DECLINED')
    assert ticket(customer).status_code == ticket(operator).status_code == 409
    accepted = _invite(client, operator, handoff)
    assert accepted != pending
    _answer(client, customer, handoff, accepted, 'ACCEPTED')
    if profile == 'LOCAL_RELAY' or release:
        with monkeypatch.context() as disabled:
            disabled.setattr(settings, 'gsm_human_relay_enabled', False)
            if release:
                disabled.setattr(settings, 'gsm_release_voice_mode', 'OFF')
            assert ticket(customer).status_code == ticket(operator).status_code == 503

    app = FastAPI()
    app.add_api_websocket_route(PATH, host.handle)

    def send(socket, kind, **payload):
        socket.send_json(dict(version='1.0', type=f'client.{kind}', event_id=str(uuid4()),
                              call_session_id=call, payload=payload))

    def receive(socket, kind):
        event = socket.receive_json()
        assert event['type'] == f'server.{kind}'
        assert event['call_session_id'] == call
        return event['payload']

    def start(socket, role, issued):
        assert issued.json()['data']['websocket_url'] == endpoint
        send(socket, 'session.start', ticket=issued.json()['data']['ticket'], resume_after_seq=0)
        ready = receive(socket, 'session.ready')
        assert ready['controller'] == 'HUMAN'
        assert ready['actor_role'] == role

    def peer_generation(socket):
        return receive(socket, 'human.peer')['relay_generation']

    customer_frame = base64.b64encode(bytes([1, 2]) * 320).decode()
    operator_frame = base64.b64encode(bytes([3, 4]) * 320).decode()

    def transmit(sender, receiver, generation, pcm):
        turn = str(uuid4())
        send(sender, 'audio.start', turn_id=turn, relay_generation=generation)
        send(sender, 'audio.append', turn_id=turn, relay_generation=generation,
             chunk_index=0, pcm_s16le_base64=pcm)
        started = receive(receiver, 'response.started')
        assert started['kind'] == 'HUMAN_AUDIO'
        assert receive(receiver, 'audio.chunk') == {
            'response_id': started['response_id'], 'audio_epoch': started['audio_epoch'],
            'chunk_index': 0, 'pcm_s16le_base64': pcm,
        }
        # A duplicate append cannot create another response or chunk.
        send(sender, 'audio.append', turn_id=turn, relay_generation=generation,
             chunk_index=0, pcm_s16le_base64=pcm)
        send(sender, 'audio.commit', turn_id=turn, relay_generation=generation, last_chunk_index=0)
        assert receive(receiver, 'response.finished') == {
            'response_id': started['response_id'], 'audio_epoch': started['audio_epoch'], 'last_chunk_index': 0,
        }
        send(sender, 'ping', nonce='no-local-audio')
        assert receive(sender, 'pong')['nonce'] == 'no-local-audio'

    with TestClient(app) as ws_client:
        def socket():
            return ws_client.websocket_connect(PATH, headers={'Origin': origin})

        with socket() as customer_socket:
            start(customer_socket, 'CUSTOMER', ticket(customer))
            with socket() as operator_socket:
                start(operator_socket, 'OPERATOR', ticket(operator))
                previous = peer_generation(customer_socket)
                assert previous and peer_generation(operator_socket) == previous
                transmit(customer_socket, operator_socket, previous, customer_frame)
                transmit(operator_socket, customer_socket, previous, operator_frame)

                interrupted = str(uuid4())
                send(customer_socket, 'audio.start', turn_id=interrupted, relay_generation=previous)
                send(customer_socket, 'audio.append', turn_id=interrupted, relay_generation=previous,
                     chunk_index=0, pcm_s16le_base64=customer_frame)
                started = receive(operator_socket, 'response.started')
                receive(operator_socket, 'audio.chunk')
                send(operator_socket, 'interrupt', response_id=started['response_id'],
                     audio_epoch=started['audio_epoch'])
                send(operator_socket, 'ping', nonce='interrupted')
                assert receive(operator_socket, 'pong')['nonce'] == 'interrupted'
                send(customer_socket, 'audio.append', turn_id=interrupted, relay_generation=previous,
                     chunk_index=1, pcm_s16le_base64=customer_frame)
                send(customer_socket, 'audio.commit', turn_id=interrupted, relay_generation=previous, last_chunk_index=1)
                send(customer_socket, 'ping', nonce='committed')
                assert receive(customer_socket, 'pong')['nonce'] == 'committed'
                send(operator_socket, 'ping', nonce='no-interrupted-pcm')
                assert receive(operator_socket, 'pong')['nonce'] == 'no-interrupted-pcm'
                transmit(operator_socket, customer_socket, previous, operator_frame)

                with socket() as duplicate:
                    send(duplicate, 'session.start', ticket=ticket(operator).json()['data']['ticket'], resume_after_seq=0)
                    with pytest.raises(WebSocketDisconnect):
                        duplicate.receive_json()
            assert peer_generation(customer_socket) is None

            with socket() as reconnected:
                start(reconnected, 'OPERATOR', ticket(operator))
                generation = peer_generation(customer_socket)
                assert generation and generation != previous and peer_generation(reconnected) == generation
                stale_turn = str(uuid4())
                send(customer_socket, 'audio.start', turn_id=stale_turn, relay_generation=previous)
                send(customer_socket, 'audio.append', turn_id=stale_turn, relay_generation=previous,
                     chunk_index=0, pcm_s16le_base64=customer_frame)
                transmit(customer_socket, reconnected, generation, customer_frame)

                replaced_ticket = ticket(operator)
                with connect() as db:
                    db.execute('UPDATE handoff_requests SET voice_invitation=%s WHERE id=%s',
                               (Jsonb({'invitation_id': str(uuid4()), 'status': 'ACCEPTED'}), handoff))
                with socket() as stale:
                    send(stale, 'session.start', ticket=replaced_ticket.json()['data']['ticket'], resume_after_seq=0)
                    with pytest.raises(WebSocketDisconnect):
                        stale.receive_json()
                with pytest.raises(WebSocketDisconnect):
                    while True:
                        assert peer_generation(reconnected) is None


def test_relay_admission_preserves_peer_and_cleans_failed_db_connection(monkeypatch):
    monkeypatch.setattr(voice_host, 'MAX_HUMAN_ROOMS', 1)
    call, other_call = uuid4(), uuid4()
    invitation = uuid4()
    tickets = {'customer-a': Ticket(uuid4(), call, 'CUSTOMER', 1, datetime.now(UTC), invitation),
               'operator-a': Ticket(uuid4(), call, 'OPERATOR', 1, datetime.now(UTC), invitation),
               'customer-b': Ticket(uuid4(), other_call, 'CUSTOMER', 1, datetime.now(UTC), uuid4())}

    class Connection:
        closed = False

        def commit(self):
            pass

        def close(self):
            self.closed = True

    connection = Connection()

    class Backend:
        attempts = 0

        def authenticate(self, call_id, token, _origin):
            ticket = tickets[token.removeprefix('synthetic-ticket-')]
            assert call_id == ticket.call_id
            return ticket

        def open_human_connection(self):
            self.attempts += 1
            if self.attempts == 1:
                raise OperationalError('PostgreSQL connection slots exhausted')
            assert self.attempts == 2
            return connection

        def human_state(self, db, _ticket, _peer_ticket, *, ready):
            assert db is connection
            return (2, 4) if ready else None

    host = VoiceHost(Backend(), None, None, None, origins={ORIGIN}, human_only=True)
    app = FastAPI()
    app.add_api_websocket_route(PATH, host.handle)

    def start(socket, identity):
        socket.send_json(dict(version='1.0', type='client.session.start', event_id=str(uuid4()),
                              call_session_id=str(tickets[identity].call_id),
                              payload={'ticket': f'synthetic-ticket-{identity}', 'resume_after_seq': 0}))

    with TestClient(app) as client:
        def open_socket():
            return client.websocket_connect(PATH, headers={'Origin': ORIGIN})

        with open_socket() as binary:
            binary.send_bytes(bytes(640))
            with pytest.raises(WebSocketDisconnect) as invalid:
                binary.receive_json()
            assert invalid.value.code == 1008
        assert not host.human_rooms

        with open_socket() as exhausted:
            start(exhausted, 'customer-a')
            with pytest.raises(WebSocketDisconnect) as unavailable:
                exhausted.receive_json()
            assert unavailable.value.code == 1011
        assert not host.human_rooms

        with open_socket() as customer:
            start(customer, 'customer-a')
            assert customer.receive_json()['type'] == 'server.session.ready'
            with open_socket() as excess:
                start(excess, 'customer-b')
                with pytest.raises(WebSocketDisconnect) as rejected:
                    excess.receive_json()
                assert rejected.value.code == 1008
            with open_socket() as operator:
                start(operator, 'operator-a')
                assert operator.receive_json()['type'] == 'server.session.ready'
                assert operator.receive_json()['payload']['relay_generation']
                assert customer.receive_json()['payload']['relay_generation']
    assert not host.human_rooms and connection.closed


@pytest.mark.skipif(os.getenv('GSM_HUMAN_RELAY_BROWSER_TEST') != '1',
                    reason='Opt in with Chromium and npm ci installed')
def test_browser_duplex_pcm_stops_on_resolve(client, monkeypatch):
    """Two browser transports capture and play distinguishable audio at once."""
    from src.gsm.api import router

    ui_port, api_port = _server_port(), _server_port()
    origin = f'http://127.0.0.1:{ui_port}'
    api = f'http://127.0.0.1:{api_port}'
    voice_origin = f'ws://127.0.0.1:{ui_port}'
    settings = get_settings()
    monkeypatch.setattr(settings, 'cors_origins', origin)
    monkeypatch.setattr(settings, 'gsm_voice_ws_url', voice_origin + PATH)
    host = VoiceHost(GsmVoiceStore(), None, None, None, origins={origin}, human_only=True)
    monkeypatch.setattr(client.app.state, 'voice_host', host, raising=False)

    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call = create_call(client, customer, 'LIVE')
    waiting = post(client, f'/calls/{call}/handoffs', customer, {
        'reason_code': 'CUSTOMER_REQUEST', 'expected_context_revision': 0,
    })
    assert waiting.status_code == 201
    handoff = waiting.json()['data']['handoff_request_id']
    assert post(client, f'/operator/handoffs/{handoff}/claim', operator).status_code == 200
    accepted = _invite(client, operator, handoff)
    _answer(client, customer, handoff, accepted, 'ACCEPTED')

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.add_api_websocket_route(PATH, host.handle)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=api_port, log_level='warning'))
    worker = Thread(target=server.run, daemon=True)
    worker.start()

    try:
        deadline = time.monotonic() + 10
        while not server.started:
            assert worker.is_alive() and time.monotonic() < deadline, 'Relay test host failed to start'
            time.sleep(.02)

        def issue(actor):
            response = post(client, f'/calls/{call}/stream-tickets', actor)
            assert response.status_code == 200
            return response.json()['data']

        payload = dict(api=api, origin=origin, voiceOrigin=voice_origin, call=call, handoff=handoff,
                       customerTicket=issue(customer), operatorTicket=issue(operator), operatorAuth=operator)
        frontend = Path(__file__).resolve().parents[2] / 'frontend'
        try:
            result = subprocess.run(['node', 'tests/voice/human-relay-browser.mjs'], cwd=frontend,
                                    input=json.dumps(payload), text=True, timeout=60)
        except subprocess.TimeoutExpired:
            pytest.fail('Chromium relay harness timed out', pytrace=False)
        assert result.returncode == 0, 'Chromium relay harness failed'
    finally:
        server.should_exit = True
        worker.join(timeout=5)
        assert not worker.is_alive()
    assert not host.human_rooms
    assert post(client, f'/calls/{call}/stream-tickets', customer).status_code == 409
    assert post(client, f'/calls/{call}/stream-tickets', operator).status_code == 404
