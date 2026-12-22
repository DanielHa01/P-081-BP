"""Barrier-driven races between LiveKit dispatch/rejoin and a same-call human handoff (real PostgreSQL)."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from src.config import get_settings
from src.gsm import livekit_sessions as sessions
from src.gsm.auth import GsmError, authenticate, now
from src.gsm.db import connect
from src.gsm.tickets import Ticket
from src.services.voice_booking.host import PATH, GsmVoiceStore, VoiceHost
from tests.test_api.test_gsm_postgres import CUSTOMER, OPERATOR, create_call, login, post
from tests.test_api.test_gsm_postgres import client as postgres_client

client = postgres_client
WAIT = 15


class Rig:
    """One LIVE call with a scripted media port whose dispatch can be held in flight."""

    def __init__(self, client, monkeypatch):
        self.client = client
        self.customer, self.operator = login(client, CUSTOMER), login(client, OPERATOR)
        settings = get_settings()
        origin = 'https://relay.example.test'
        for key, value in {
            'app_env': 'production', 'gsm_release_voice_mode': 'FULL',
            'gsm_manual_input_policy': 'NONVOICE_PILOT', 'gsm_livekit_enabled': True,
            'gsm_livekit_api_key': 'fixture',
            'gsm_livekit_api_secret': type(settings.gsm_livekit_api_secret)(str(uuid4())),
            'gsm_livekit_url': 'wss://relay.example.test/', 'gsm_livekit_api_url': 'http://livekit:7880',
            'gsm_web_session_origins': origin, 'gsm_voice_ws_url': 'wss://relay.example.test' + PATH,
            'cors_origins': origin,
        }.items():
            monkeypatch.setattr(settings, key, value)
        self.dispatched, self.cleaned = [], []
        self.hold = {}  # owner_id -> (in_flight, release) events
        self.fail_cleanup = False
        monkeypatch.setattr(sessions, 'media_port', lambda: SimpleNamespace(dispatch=self._dispatch, cleanup=self._cleanup))
        monkeypatch.setattr(client.app.state, 'voice_host', VoiceHost(GsmVoiceStore(), None, None, None, origins={origin}),
                            raising=False)
        self.call = create_call(client, self.customer, 'LIVE')
        self.path = f'/calls/{self.call}'

    def _dispatch(self, owner):
        self.dispatched.append(owner['owner_id'])
        gate = self.hold.get(owner['owner_id'])
        if gate:
            gate[0].set()
            assert gate[1].wait(WAIT), 'test never released the dispatch'
        return f"dispatch-{len(self.dispatched)}"

    def _cleanup(self, room):
        self.cleaned.append(room)
        if self.fail_cleanup:
            raise RuntimeError('media outage')

    def gate(self, session_id):
        self.hold[session_id] = (Event(), Event())
        return self.hold[session_id]

    def snapshot(self):
        response = self.client.get('/api/v1' + self.path, headers=self.customer)
        assert response.status_code == 200
        return response.json()['data']

    def actor(self):
        with connect() as db:
            return authenticate(db, self.customer['Authorization'])

    def body(self, request_id, previous=None, state=None):
        state = state or self.snapshot()
        return SimpleNamespace(request_id=request_id, previous_session_id=previous,
                               expected_context_revision=state['context_revision'],
                               expected_audio_epoch=state['audio_epoch'])

    def reserve(self, body):
        with connect() as db:
            return sessions.reserve(db, self.actor(), self.call, body)

    def join(self, request_id, previous=None):
        """The two-step server join: reserve, then at-most-once remote dispatch."""
        self.reserve(self.body(request_id, previous))
        sessions.dispatch_once(self.actor(), self.call, request_id)

    def owner(self):
        with connect() as db:
            call = db.execute('SELECT id FROM call_sessions WHERE id=%s', (self.call,)).fetchone()
            return sessions.owner_for(db, call)

    def cleanup_row(self, room):
        with connect() as db:
            return db.execute('SELECT * FROM voice_room_cleanup WHERE room_name=%s', (room,)).fetchone()

    def known_session_ids(self):
        with connect() as db:
            return {r['id'] for r in db.execute('SELECT id FROM voice_session_ids WHERE call_id=%s', (self.call,)).fetchall()}

    def handoff(self):
        state = self.snapshot()
        created = post(self.client, self.path + '/handoffs', self.customer,
                       {'reason_code': 'CUSTOMER_REQUEST', 'expected_context_revision': state['context_revision']})
        assert created.status_code == 201, created.text
        return created.json()['data']['handoff_request_id']

    def resume_to_agent(self, handoff):
        assert post(self.client, f'/operator/handoffs/{handoff}/claim', self.operator).status_code == 200
        invitation = post(self.client, f'/operator/handoffs/{handoff}/voice-invitations', self.operator)
        assert invitation.status_code == 200
        answered = post(self.client, f'/handoffs/{handoff}/voice-invitations/answer', self.customer,
                        {'invitation_id': invitation.json()['data']['invitation_id'], 'status': 'ACCEPTED'})
        assert answered.status_code == 200
        resolved = post(self.client, f'/operator/handoffs/{handoff}/resolve', self.operator, {'outcome': 'RESUME_AGENT', 'resolution_note': ''})
        assert resolved.status_code == 200, resolved.text


@pytest.fixture
def rig(client, monkeypatch):
    return Rig(client, monkeypatch)


def _in_thread(pool, function, *args):
    return pool.submit(function, *args)


def _assert_stale(error):
    assert error.status == 409 and error.data['code'] == 'VOICE_OWNER_STALE'


def test_dispatch_in_flight_when_handoff_commits_never_becomes_ready(rig):
    """A create that returns after the handoff fenced the generation must not resurrect or leak it."""
    session = uuid4()
    in_flight, release = rig.gate(session)
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(1) as pool:
        late = _in_thread(pool, sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        owner = rig.owner()
        assert owner['dispatch_state'] == 'SENDING' and owner['active']
        room = owner['room_name']
        epoch_before = rig.snapshot()['audio_epoch']

        rig.handoff()  # commits while the remote create is still outstanding (no DB lock is held across it)
        fenced = rig.owner()
        assert not fenced['active'] and fenced['dispatch_state'] == 'CLOSED' and fenced['dispatch_id'] is None
        queued = rig.cleanup_row(room)
        assert queued and queued['uncertain'], 'SENDING at revoke must queue UNCERTAIN cleanup'
        epoch_fenced = rig.snapshot()['audio_epoch']
        assert epoch_fenced == epoch_before + 1

        release.set()
        with pytest.raises(GsmError) as caught:
            late.result(WAIT)
        _assert_stale(caught.value)

    final = rig.owner()
    assert not final['active'] and final['dispatch_state'] == 'CLOSED' and final['dispatch_id'] is None
    assert rig.snapshot()['audio_epoch'] == epoch_fenced, 'late return must not bump the epoch again'
    assert rig.cleanup_row(room)['uncertain'] and rig.cleanup_row(room)['claim_id'] is None
    # Every media-bound command and credential path rejects the fenced generation.
    with connect() as db:
        for attempt in (lambda: sessions.credentials(db, rig.actor(), rig.call, session),
                        lambda: sessions.heartbeat(db, rig.actor(), rig.call, session),
                        lambda: sessions._current(db, rig.actor(), rig.call, session)):
            with pytest.raises(GsmError) as caught:
                attempt()
            _assert_stale(caught.value)
            db.rollback()
        call = db.execute('SELECT * FROM call_sessions WHERE id=%s', (rig.call,)).fetchone()
        with pytest.raises(GsmError):
            sessions.require_native_graph_owner(db, call, session)
    sessions.cleanup_once()
    assert rig.cleaned == [room]
    assert rig.dispatched == [session], 'at-most-once: the fenced generation is never redispatched'


def test_failed_cleanup_after_late_dispatch_stays_queued(rig):
    session = uuid4()
    in_flight, release = rig.gate(session)
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(1) as pool:
        late = _in_thread(pool, sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        room = rig.owner()['room_name']
        rig.handoff()
        release.set()
        with pytest.raises(GsmError):
            late.result(WAIT)
    rig.fail_cleanup = True
    sessions.cleanup_once()
    kept = rig.cleanup_row(room)
    assert kept and kept['last_outcome'] == 'FAILED' and kept['claim_id'] is None and kept['not_before'] > kept['last_checked_at']
    assert rig.cleaned == [room]


def test_old_late_dispatch_cannot_touch_resumed_native_generation(rig):
    """After RESUME_AGENT a new generation exists; the old create returning must not alter it."""
    old, new = uuid4(), uuid4()
    in_flight, release = rig.gate(old)
    rig.reserve(rig.body(old))
    with ThreadPoolExecutor(1) as pool:
        late = _in_thread(pool, sessions.dispatch_once, rig.actor(), rig.call, old)
        assert in_flight.wait(WAIT)
        old_room = rig.owner()['room_name']
        rig.resume_to_agent(rig.handoff())
        assert rig.snapshot()['status'] == 'ACTIVE'
        rig.join(new, previous=None)  # old owner is already inactive, so a fresh generation is allowed
        fresh = rig.owner()
        assert fresh['owner_id'] == new and fresh['active'] and fresh['dispatch_state'] == 'READY'
        assert fresh['generation'] == 2

        release.set()
        with pytest.raises(GsmError) as caught:
            late.result(WAIT)
        _assert_stale(caught.value)

    after = rig.owner()
    assert after['owner_id'] == new and after['active'] and after['dispatch_state'] == 'READY'
    assert after['dispatch_id'] == fresh['dispatch_id'] != None  # noqa: E711
    assert rig.cleanup_row(old_room) and rig.cleanup_row(after['room_name']) is None
    with connect() as db:
        assert sessions.heartbeat(db, rig.actor(), rig.call, new)['session_id'] == new
        with pytest.raises(GsmError):
            sessions.heartbeat(db, rig.actor(), rig.call, old)
    assert rig.known_session_ids() == {old, new}


def test_duplicate_join_retry_while_dispatch_in_flight_retires_generation_without_second_create(rig):
    """Same request id retried mid-flight: exactly one remote create; the generation is retired, never doubled."""
    session = uuid4()
    in_flight, release = rig.gate(session)
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(1) as pool:
        first = _in_thread(pool, sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        room = rig.owner()['room_name']
        with pytest.raises(GsmError) as retried:
            sessions.dispatch_once(rig.actor(), rig.call, session)
        assert retried.value.status == 503 and retried.value.data['code'] == 'VOICE_DISPATCH_UNCERTAIN'
        release.set()
        with pytest.raises(GsmError) as caught:
            first.result(WAIT)
        _assert_stale(caught.value)
    assert rig.dispatched == [session]
    owner = rig.owner()
    assert not owner['active'] and owner['dispatch_state'] == 'CLOSED'
    assert rig.cleanup_row(room)['uncertain']


def test_concurrent_native_rejoin_has_single_winner(rig):
    """Two tabs rejoin from the same current session with the same fence values; exactly one owns the call."""
    first = uuid4()
    rig.join(first)
    state = rig.snapshot()
    first_room = rig.owner()['room_name']
    contenders = [uuid4(), uuid4()]
    barrier = Barrier(2)

    def rejoin(request_id):
        body = rig.body(request_id, previous=first, state=state)
        barrier.wait(WAIT)
        try:
            rig.reserve(body)
            return 'won'
        except GsmError as error:
            _assert_stale(error)
            return 'stale'

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(rejoin, contenders))
    assert sorted(outcomes) == ['stale', 'won']
    winner = contenders[outcomes.index('won')]
    loser = contenders[outcomes.index('stale')]
    owner = rig.owner()
    assert owner['owner_id'] == winner and owner['active'] and owner['generation'] == 2
    assert owner['dispatch_state'] == 'PENDING'
    assert rig.snapshot()['audio_epoch'] == state['audio_epoch'] + 1
    assert rig.known_session_ids() == {first, winner}, 'the losing request id must not be burned or recorded'
    assert rig.cleanup_row(first_room) and rig.cleanup_row(owner['room_name']) is None
    with pytest.raises(GsmError) as caught:
        sessions.dispatch_once(rig.actor(), rig.call, loser)
    _assert_stale(caught.value)
    sessions.dispatch_once(rig.actor(), rig.call, winner)
    assert rig.owner()['dispatch_state'] == 'READY' and rig.dispatched == [first, winner]


def test_rejoin_racing_handoff_never_leaves_active_owner_on_human_call(rig):
    """Handoff and a rejoin that both pass revision checks serialize on the call row; no active owner may survive."""
    first = uuid4()
    rig.join(first)
    state = rig.snapshot()
    barrier = Barrier(2)

    def rejoin():
        body = rig.body(uuid4(), previous=first, state=state)
        barrier.wait(WAIT)
        try:
            rig.reserve(body)
            return 'joined'
        except GsmError as error:
            return error.data['code']

    def hand_off():
        barrier.wait(WAIT)
        return post(rig.client, rig.path + '/handoffs', rig.customer,
                    {'reason_code': 'CUSTOMER_REQUEST', 'expected_context_revision': state['context_revision']}).status_code

    with ThreadPoolExecutor(2) as pool:
        joined, handed = pool.submit(rejoin), pool.submit(hand_off)
        joined_result, handoff_status = joined.result(WAIT), handed.result(WAIT)

    status = rig.snapshot()['status']
    owner = rig.owner()
    if status == 'ACTIVE':
        # Rejoin won the lock, then the handoff either lost on a stale revision/epoch or ran after and fenced it.
        assert handoff_status in (409, 422), (joined_result, handoff_status)
    else:
        assert handoff_status == 201 and status in ('WAITING_HUMAN', 'HUMAN_ACTIVE')
        assert not owner['active'] and owner['dispatch_state'] == 'CLOSED', (joined_result, owner)
        assert rig.cleanup_row(owner['room_name']), 'fenced room must have a durable cleanup record'


def test_human_relay_fence_rejects_an_active_rtc_owner_even_with_a_valid_accepted_pair(rig):
    """Defence in depth: an (impossible-by-API) active LIVEKIT owner on a HUMAN_ACTIVE call blocks tickets and relay auth."""
    from datetime import timedelta

    session = uuid4()
    rig.join(session)
    handoff = rig.handoff()
    assert post(rig.client, f'/operator/handoffs/{handoff}/claim', rig.operator).status_code == 200
    invitation = post(rig.client, f'/operator/handoffs/{handoff}/voice-invitations', rig.operator).json()['data']['invitation_id']
    assert post(rig.client, f'/handoffs/{handoff}/voice-invitations/answer', rig.customer,
                {'invitation_id': invitation, 'status': 'ACCEPTED'}).status_code == 200
    state = rig.snapshot()
    assert not rig.owner()['active']
    customer = rig.actor()
    ticket = Ticket(customer['id'], rig.call, 'CUSTOMER', state['audio_epoch'], now() + timedelta(seconds=30), UUID(invitation))
    store = GsmVoiceStore()
    assert post(rig.client, rig.path + '/stream-tickets', rig.customer).status_code in (200, 201)
    with connect() as db:
        store.human_state(db, ticket)  # authorized while the RTC row is revoked
        db.rollback()
        db.execute('UPDATE call_voice_owners SET active=true WHERE call_id=%s', (rig.call,))
        db.commit()
    assert post(rig.client, rig.path + '/stream-tickets', rig.customer).status_code == 409
    with connect() as db:
        with pytest.raises(GsmError):
            store.human_state(db, ticket)
