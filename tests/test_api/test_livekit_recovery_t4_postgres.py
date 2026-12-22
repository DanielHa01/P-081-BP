# ruff: noqa: F811 (imported pytest fixtures are shadowed by test arguments)
"""T4 audit: ownership/refresh, retry vs release, termination and NONVOICE_PILOT races (real PostgreSQL).

Reuses the ownership and media fixtures from the T2 handoff checks.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from src.config import get_settings
from src.gsm import livekit_sessions as sessions
from src.gsm import voice
from src.gsm.auth import GsmError, now
from src.gsm.db import connect
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.gsm_turns import FinalTurn
from tests.test_api.test_gsm_postgres import post
from tests.test_api.test_livekit_handoff_race_postgres import (  # noqa: F401
    WAIT,
    _assert_stale,
    client,  # noqa: F401
    rig,
)


def _sql(rig, text, *args):
    with connect() as db:
        db.execute(text, args)


def _call(rig):
    with connect() as db:
        return db.execute('SELECT * FROM call_sessions WHERE id=%s', (rig.call,)).fetchone()


def _end(rig):
    response = post(rig.client, rig.path + '/end', rig.customer, {'reason': 'CUSTOMER_ENDED'})
    assert response.status_code == 200, response.text


def _cleanup_count(rig):
    with connect() as db:
        return db.execute('SELECT count(*) AS n FROM voice_room_cleanup').fetchone()['n']


def _heartbeat(rig, session):
    with connect() as db:
        return sessions.heartbeat(db, rig.actor(), rig.call, session)


def _credentials(rig, session):
    with connect() as db:
        return sessions.credentials(db, rig.actor(), rig.call, session)


def _release(rig, session):
    with connect() as db:
        sessions.release(db, rig.actor(), rig.call, session)


# ---------------------------------------------------------------- ownership / refresh

def test_heartbeat_extends_only_the_lease_and_never_the_epoch(rig):
    session = uuid4()
    rig.join(session)
    before, epoch = rig.owner(), rig.snapshot()['audio_epoch']
    _sql(rig, "UPDATE call_voice_owners SET lease_expires_at=now()+interval '2 seconds' WHERE call_id=%s", rig.call)
    described = _heartbeat(rig, session)
    after = rig.owner()
    assert after['lease_expires_at'] > now() + timedelta(seconds=30)
    assert after['generation'] == before['generation'] and after['dispatch_id'] == before['dispatch_id']
    assert described['audio_epoch'] == epoch == rig.snapshot()['audio_epoch']
    # worker_expires_at is written at reserve and never refreshed or read (dead fence) - see review F-OWN-3.
    assert after['worker_expires_at'] == before['worker_expires_at']


def test_expired_lease_cannot_be_refreshed_before_the_sweep_runs(rig):
    session = uuid4()
    rig.join(session)
    _sql(rig, "UPDATE call_voice_owners SET lease_expires_at=now()-interval '1 second' WHERE call_id=%s", rig.call)
    with pytest.raises(GsmError) as caught:
        _heartbeat(rig, session)
    _assert_stale(caught.value)
    # The refusal does not itself fence: the row is still active until the sweeper (or a rejoin) acts.
    assert rig.owner()['active']
    epoch = rig.snapshot()['audio_epoch']
    sessions.lease_sweep_once()
    fenced = rig.owner()
    assert not fenced['active'] and fenced['dispatch_state'] == 'CLOSED'
    assert rig.snapshot()['audio_epoch'] == epoch + 1
    assert rig.cleanup_row(fenced['room_name']) and not rig.cleanup_row(fenced['room_name'])['uncertain']
    sessions.lease_sweep_once()  # idempotent: no second bump, no second row
    assert rig.snapshot()['audio_epoch'] == epoch + 1 and _cleanup_count(rig) == 1


def test_heartbeat_racing_sweep_at_expiry_has_one_deterministic_loser(rig):
    session = uuid4()
    rig.join(session)
    _sql(rig, "UPDATE call_voice_owners SET lease_expires_at=now()-interval '1 second' WHERE call_id=%s", rig.call)
    barrier = Barrier(2)

    def beat():
        barrier.wait(WAIT)
        try:
            _heartbeat(rig, session)
            return 'refreshed'
        except GsmError as error:
            _assert_stale(error)
            return 'stale'

    def sweep():
        barrier.wait(WAIT)
        sessions.lease_sweep_once()

    with ThreadPoolExecutor(2) as pool:
        beating, sweeping = pool.submit(beat), pool.submit(sweep)
        sweeping.result(WAIT)
        assert beating.result(WAIT) == 'stale', 'an already expired lease must never be resurrected'
    assert not rig.owner()['active']


def test_old_session_cannot_refresh_or_release_the_replacement(rig):
    old, new = uuid4(), uuid4()
    rig.join(old)
    rig.join(new, previous=old)
    for attempt in (lambda: _heartbeat(rig, old), lambda: _release(rig, old)):
        with pytest.raises(GsmError) as caught:
            attempt()
        _assert_stale(caught.value)
    live = rig.owner()
    assert live['owner_id'] == new and live['active'] and live['dispatch_state'] == 'READY'
    assert _heartbeat(rig, new)['session_id'] == new


def test_replay_of_the_active_request_id_is_idempotent(rig):
    session = uuid4()
    rig.join(session)
    state = rig.snapshot()
    first = rig.owner()
    again = rig.reserve(rig.body(session, state=state))
    assert again['owner_id'] == session and again['generation'] == first['generation']
    assert rig.snapshot()['audio_epoch'] == state['audio_epoch'] and _cleanup_count(rig) == 0
    sessions.dispatch_once(rig.actor(), rig.call, session)  # READY: no second remote create
    assert rig.dispatched == [session]


def test_rejoin_after_expiry_without_a_sweep_still_fences_and_cleans_the_old_room(rig):
    old, new = uuid4(), uuid4()
    rig.join(old)
    old_room = rig.owner()['room_name']
    _sql(rig, "UPDATE call_voice_owners SET lease_expires_at=now()-interval '1 second' WHERE call_id=%s", rig.call)
    rig.join(new)  # previous_session_id omitted: allowed only because the old lease is dead
    assert rig.owner()['owner_id'] == new and rig.owner()['generation'] == 2
    assert rig.cleanup_row(old_room) and rig.cleanup_row(rig.owner()['room_name']) is None


# ---------------------------------------------------------------- retry vs release

def test_release_during_dispatch_in_flight_never_becomes_ready_and_queues_uncertain_cleanup(rig):
    session = uuid4()
    in_flight, release = rig.gate(session)
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(1) as pool:
        late = pool.submit(sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        room, epoch = rig.owner()['room_name'], rig.snapshot()['audio_epoch']
        _release(rig, session)
        assert rig.cleanup_row(room)['uncertain'] and rig.snapshot()['audio_epoch'] == epoch + 1
        release.set()
        with pytest.raises(GsmError) as caught:
            late.result(WAIT)
        _assert_stale(caught.value)
    final = rig.owner()
    assert not final['active'] and final['dispatch_state'] == 'CLOSED' and final['dispatch_id'] is None
    assert rig.snapshot()['audio_epoch'] == epoch + 1
    assert rig.cleanup_row(room)['uncertain'] and rig.dispatched == [session]


def test_release_is_idempotent_and_a_released_request_id_is_burned(rig):
    session = uuid4()
    rig.join(session)
    epoch = rig.snapshot()['audio_epoch']
    _release(rig, session)
    _release(rig, session)  # client retry of DELETE: no extra bump, no extra cleanup
    assert rig.snapshot()['audio_epoch'] == epoch + 1 and _cleanup_count(rig) == 1
    with pytest.raises(GsmError) as caught:  # retry of the original join with the same request id
        rig.reserve(rig.body(session))
    _assert_stale(caught.value)
    fresh = uuid4()
    rig.join(fresh, previous=session)  # the documented recovery: new id, previous = released id
    assert rig.owner()['owner_id'] == fresh and rig.owner()['generation'] == 2


def test_concurrent_duplicate_dispatch_retries_issue_exactly_one_remote_create(rig):
    session = uuid4()
    rig.reserve(rig.body(session))
    barrier = Barrier(2)

    def dispatch():
        barrier.wait(WAIT)
        try:
            sessions.dispatch_once(rig.actor(), rig.call, session)
            return 'ok'
        except GsmError as error:
            return error.data['code']

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(lambda _: dispatch(), range(2)))
    assert rig.dispatched == [session], outcomes
    owner = rig.owner()
    if owner['active']:
        assert owner['dispatch_state'] == 'READY' and owner['dispatch_id'] and outcomes == ['ok', 'ok']
    else:  # the retry overtook the create and retired the generation (current at-most-once policy)
        assert owner['dispatch_state'] == 'CLOSED' and rig.cleanup_row(owner['room_name'])['uncertain']


def test_release_racing_rejoin_never_lets_the_old_release_revoke_the_new_owner(rig):
    old, new = uuid4(), uuid4()
    rig.join(old)
    state = rig.snapshot()
    barrier = Barrier(2)

    def rejoin():
        body = rig.body(new, previous=old, state=state)
        barrier.wait(WAIT)
        try:
            rig.reserve(body)
            return 'won'
        except GsmError as error:
            _assert_stale(error)  # release bumped the epoch first, so the rejoin's fence value is stale
            return 'stale'

    def release_old():
        barrier.wait(WAIT)
        try:
            _release(rig, old)
            return 'released'
        except GsmError as error:
            _assert_stale(error)  # rejoin installed `new` first
            return 'stale'

    with ThreadPoolExecutor(2) as pool:
        joined, released = pool.submit(rejoin), pool.submit(release_old)
        joined_result, released_result = joined.result(WAIT), released.result(WAIT)
    owner = rig.owner()
    if joined_result == 'won':
        assert released_result == 'stale' and owner['owner_id'] == new and owner['active']
    else:
        assert released_result == 'released' and not owner['active'] and owner['owner_id'] == old


def test_release_racing_heartbeat_ends_fenced_and_never_resurrects(rig):
    session = uuid4()
    rig.join(session)
    barrier = Barrier(2)

    def beat():
        barrier.wait(WAIT)
        try:
            _heartbeat(rig, session)
        except GsmError as error:
            _assert_stale(error)

    def drop():
        barrier.wait(WAIT)
        _release(rig, session)

    with ThreadPoolExecutor(2) as pool:
        for future in [pool.submit(beat), pool.submit(drop)]:
            future.result(WAIT)
    owner = rig.owner()
    assert not owner['active'] and owner['dispatch_state'] == 'CLOSED'
    assert owner['lease_expires_at'] is not None and _cleanup_count(rig) == 1


# ---------------------------------------------------------------- termination

def test_end_call_during_dispatch_in_flight_fences_once_and_late_create_is_cleaned(rig):
    session = uuid4()
    in_flight, release = rig.gate(session)
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(1) as pool:
        late = pool.submit(sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        room = rig.owner()['room_name']
        _end(rig)
        ended = _call(rig)
        assert ended['status'] == 'ENDED' and rig.cleanup_row(room)['uncertain']
        release.set()
        with pytest.raises(GsmError) as caught:
            late.result(WAIT)
        _assert_stale(caught.value)
    assert _call(rig)['audio_epoch'] == ended['audio_epoch'], 'late return must not bump an ended call'
    final = rig.owner()
    assert not final['active'] and final['dispatch_state'] == 'CLOSED' and final['dispatch_id'] is None
    sessions.cleanup_once()
    assert rig.cleaned == [room]


def test_end_call_after_ready_revokes_cleans_and_blocks_every_rtc_entry_point(rig):
    session = uuid4()
    rig.join(session)
    room = rig.owner()['room_name']
    _end(rig)
    _end(rig)  # idempotent
    assert _cleanup_count(rig) == 1 and not rig.owner()['active']
    for attempt in (lambda: _heartbeat(rig, session), lambda: sessions.dispatch_once(rig.actor(), rig.call, session),
                    lambda: _credentials(rig, session)):
        with pytest.raises(GsmError):
            attempt()
    with pytest.raises(GsmError) as caught:
        rig.reserve(rig.body(uuid4(), previous=session))
    assert caught.value.status == 409
    sessions.cleanup_once()
    assert rig.cleaned == [room] and rig.cleanup_row(room) is None


def test_end_call_racing_lease_sweep_leaves_one_cleanup_record_and_no_active_owner(rig):
    session = uuid4()
    rig.join(session)
    _sql(rig, "UPDATE call_voice_owners SET lease_expires_at=now()-interval '1 second' WHERE call_id=%s", rig.call)
    barrier = Barrier(2)

    def end():
        barrier.wait(WAIT)
        _end(rig)

    def sweep():
        barrier.wait(WAIT)
        sessions.lease_sweep_once()

    with ThreadPoolExecutor(2) as pool:
        for future in [pool.submit(end), pool.submit(sweep)]:
            future.result(WAIT)
    assert _call(rig)['status'] == 'ENDED'
    assert not rig.owner()['active'] and _cleanup_count(rig) == 1


def test_sweep_fences_an_orphaned_active_owner_on_a_non_active_call(rig):
    session = uuid4()
    rig.join(session)
    room = rig.owner()['room_name']
    _sql(rig, "UPDATE call_sessions SET status='ENDED',ended_at=now() WHERE id=%s", rig.call)  # simulated crash window
    sessions.lease_sweep_once()
    assert not rig.owner()['active'] and rig.cleanup_row(room)


def test_stuck_sending_generation_is_retired_by_the_sweep_and_late_create_still_cleaned(rig):
    session = uuid4()
    in_flight, release = rig.gate(session)
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(1) as pool:
        late = pool.submit(sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        room = rig.owner()['room_name']
        sessions.lease_sweep_once()  # SENDING younger than 10 s: untouched
        assert rig.owner()['active']
        _sql(rig, "UPDATE call_voice_owners SET dispatch_started_at=now()-interval '11 seconds' WHERE call_id=%s", rig.call)
        sessions.lease_sweep_once()
        assert not rig.owner()['active'] and rig.cleanup_row(room)['uncertain']
        release.set()
        with pytest.raises(GsmError) as caught:
            late.result(WAIT)
        _assert_stale(caught.value)
    assert rig.cleanup_row(room)['uncertain']


def test_late_create_return_reschedules_a_cleanup_that_is_already_claimed(rig, monkeypatch):
    """Cleanup claims the room while the create is still outstanding; the late return must keep the row alive."""
    session = uuid4()
    in_flight, release = rig.gate(session)
    cleanup_started, cleanup_release = Event(), Event()

    def slow_cleanup(room):
        rig.cleaned.append(room)
        cleanup_started.set()
        assert cleanup_release.wait(WAIT)

    monkeypatch.setattr(sessions, 'media_port',
                        lambda: SimpleNamespace(dispatch=rig._dispatch, cleanup=slow_cleanup))
    rig.reserve(rig.body(session))
    with ThreadPoolExecutor(2) as pool:
        late = pool.submit(sessions.dispatch_once, rig.actor(), rig.call, session)
        assert in_flight.wait(WAIT)
        room = rig.owner()['room_name']
        _end(rig)
        sweeper = pool.submit(sessions.cleanup_once)
        assert cleanup_started.wait(WAIT)
        claimed = rig.cleanup_row(room)
        assert claimed['claim_id'] is not None
        release.set()
        with pytest.raises(GsmError):
            late.result(WAIT)
        rescheduled = rig.cleanup_row(room)
        assert rescheduled['claim_id'] is None and rescheduled['last_outcome'] == 'RESCHEDULED'
        cleanup_release.set()
        sweeper.result(WAIT)
    # The in-flight cleanup's claim was invalidated, so it can neither delete nor mark the row done.
    assert rig.cleanup_row(room) is not None


# ---------------------------------------------------------------- NONVOICE_PILOT fallback

def _pilot(monkeypatch, policy):
    monkeypatch.setattr(get_settings(), 'gsm_manual_input_policy', policy)
    monkeypatch.setattr(get_settings(), 'gsm_geocoder_url', 'https://fixture.invalid')
    monkeypatch.setattr('src.gsm.providers._request', lambda *_a, **_k: [])


def _manual_edit(rig, revision):
    return post(rig.client, rig.path + '/address-candidates', rig.customer,
                {'slot': 'PICKUP', 'query': 'ambiguous', 'expected_context_revision': revision})


def test_pilot_manual_edit_beside_a_live_rtc_owner_bumps_revision_but_not_ownership(rig, monkeypatch):
    _pilot(monkeypatch, 'NONVOICE_PILOT')
    session = uuid4()
    rig.join(session)
    before = rig.snapshot()
    assert before['state_snapshot']['fallback']['manual_input_allowed'] is True
    assert _manual_edit(rig, before['context_revision']).status_code == 200
    after = rig.snapshot()
    assert after['context_revision'] == before['context_revision'] + 1 and after['audio_epoch'] == before['audio_epoch']
    owner = rig.owner()
    assert owner['owner_id'] == session and owner['active']
    # The RTC client learns the new revision from the heartbeat; an in-flight rejoin with the old one is refused.
    assert _heartbeat(rig, session)['context_revision'] == after['context_revision']
    with pytest.raises(GsmError) as caught:
        rig.reserve(rig.body(uuid4(), previous=session, state=before))
    assert caught.value.data['code'] == 'STALE_CONTEXT'
    # A stale-revision RTC proof for the superseded context is rejected by the shared epoch/revision guard.
    with pytest.raises(GsmError):
        with connect() as db:
            call = db.execute('SELECT * FROM call_sessions WHERE id=%s', (rig.call,)).fetchone()
            voice._active_epoch(call, before['context_revision'], before['audio_epoch'])


def test_pilot_manual_edit_racing_handoff_has_exactly_one_winner_and_fences_rtc(rig, monkeypatch):
    _pilot(monkeypatch, 'NONVOICE_PILOT')
    rig.join(uuid4())
    state = rig.snapshot()
    barrier = Barrier(2)

    def edit():
        barrier.wait(WAIT)
        return _manual_edit(rig, state['context_revision']).status_code

    def handoff():
        barrier.wait(WAIT)
        return post(rig.client, rig.path + '/handoffs', rig.customer,
                    {'reason_code': 'CUSTOMER_REQUEST', 'expected_context_revision': state['context_revision']}).status_code

    with ThreadPoolExecutor(2) as pool:
        edited, handed = pool.submit(edit), pool.submit(handoff)
        edit_status, handoff_status = edited.result(WAIT), handed.result(WAIT)
    assert (edit_status, handoff_status) in {(200, 409), (409, 201)}, (edit_status, handoff_status)
    owner = rig.owner()
    if handoff_status == 201:
        assert not owner['active'] and rig.cleanup_row(owner['room_name'])
    else:
        assert owner['active'] and rig.snapshot()['status'] == 'ACTIVE'


def test_pilot_policy_does_not_grant_a_manual_edit_after_the_call_leaves_active(rig, monkeypatch):
    _pilot(monkeypatch, 'NONVOICE_PILOT')
    rig.join(uuid4())
    state = rig.snapshot()
    _end(rig)
    denied = _manual_edit(rig, state['context_revision'])
    assert denied.status_code == 409 and denied.json()['error']['code'] == 'CALL_NOT_ACTIVE'
    assert not rig.owner()['active']


def test_unscoped_voice_fallback_grant_is_refused_for_livekit_pinned_calls(rig, monkeypatch):
    """An unscoped adapter cannot grant fallback to an active or revoked RTC owner."""
    _pilot(monkeypatch, 'VOICE_FIRST')
    session = uuid4()
    rig.join(session)
    state = rig.snapshot()
    for _ in range(2):  # live owner, then revoked owner
        with connect() as db:
            with pytest.raises(GsmError) as caught:
                voice.allow_manual_input(db, rig.actor(), rig.call, state['context_revision'])
            _assert_stale(caught.value)
        if _ == 0:
            _release(rig, session)
            state = rig.snapshot()
    assert _manual_edit(rig, state['context_revision']).status_code == 403


@pytest.mark.parametrize("policy", ["VOICE_FIRST", "NONVOICE_PILOT"])
def test_current_native_graph_fallback_preserves_draft_and_fences_old_owner(rig, monkeypatch, policy):
    _pilot(monkeypatch, "NONVOICE_PILOT")
    initial = rig.snapshot()
    response = post(rig.client, rig.path + "/booking-context", rig.customer,
                    {"booking_for": "OTHER", "expected_context_revision": initial["context_revision"]})
    assert response.status_code == 200
    monkeypatch.setattr("src.gsm.providers._request", lambda *_a, **_k: [
        {"display_name": "Fixture pickup", "place_id": 7, "lat": "21.028", "lon": "105.85"},
    ])
    candidates = post(rig.client, rig.path + "/address-candidates", rig.customer,
                      {"slot": "PICKUP", "query": "Fixture pickup", "expected_context_revision": rig.snapshot()["context_revision"]})
    assert candidates.status_code == 200
    candidate = candidates.json()["data"]["candidates"][0]["candidate_id"]
    selected = post(rig.client, rig.path + "/route-draft", rig.customer,
                    {"slot": "PICKUP", "candidate_id": candidate, "expected_context_revision": rig.snapshot()["context_revision"]})
    assert selected.status_code == 200
    _pilot(monkeypatch, policy)
    old, current = uuid4(), uuid4()
    rig.join(old)
    before = rig.snapshot()
    rig.join(current, previous=old)
    resumed = rig.snapshot()
    assert resumed["context_revision"] == before["context_revision"]
    assert resumed["audio_epoch"] == before["audio_epoch"] + 1
    assert resumed["state_snapshot"]["booking_for"] == before["state_snapshot"]["booking_for"] == "OTHER"
    assert resumed["state_snapshot"]["route"] == before["state_snapshot"]["route"]
    assert resumed["state_snapshot"]["route"]["pickup"] is not None

    backend = GsmVoiceBackend()
    customer = rig.actor()["id"]

    def grant(session, epoch, revision):
        token = voice.native_route_session.set(session)
        try:
            backend.allow_manual(FinalTurn(customer, UUID(rig.call), epoch, uuid4(), "fixture"), revision)
        finally:
            voice.native_route_session.reset(token)

    with pytest.raises(GsmError) as caught:
        grant(old, before["audio_epoch"], resumed["context_revision"])
    _assert_stale(caught.value)
    with pytest.raises(GsmError) as caught:
        grant(current, before["audio_epoch"], resumed["context_revision"])
    assert caught.value.data["code"] == "CALL_NOT_ACTIVE"
    with pytest.raises(GsmError) as caught:
        grant(current, resumed["audio_epoch"], resumed["context_revision"] - 1)
    assert caught.value.data["code"] == "STALE_CONTEXT"
    assert rig.snapshot()["state_snapshot"]["fallback"]["retry_count"] == 0

    grant(current, resumed["audio_epoch"], resumed["context_revision"])
    updated = rig.snapshot()
    assert updated["state_snapshot"]["fallback"]["manual_input_allowed"] is True
    assert updated["state_snapshot"]["fallback"]["retry_count"] == 1
    assert updated["context_revision"] == resumed["context_revision"]
    assert rig.owner()["owner_id"] == current
    assert _manual_edit(rig, updated["context_revision"]).status_code == 200
