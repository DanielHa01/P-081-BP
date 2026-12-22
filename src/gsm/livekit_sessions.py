"""Durable transport ownership. Lock call first, then owner, in every transaction.

RTC sessions intentionally have no graph, final-turn, presentation or consent port.
Remote dispatch is at-most-once: SENDING is committed before calling the media API.
An ambiguous result is never retried; reconnect creates a new fenced generation.
"""

import asyncio
import logging
import re
from datetime import timedelta
from threading import Event
from uuid import UUID, uuid4

from src.config import get_settings
from src.gsm.auth import GsmError, now, unavailable
from src.gsm.db import connect
from src.gsm.livekit_media import LiveKitMedia, configured, participant_identity, signed_token
from src.gsm.state import check_revision, emit_call_state, get_call, require_role, row, save_call

LEASE_SECONDS = 45
MAX_CLEANUP_ATTEMPTS = 8
CLEANUP_BACKOFF_BASE_SECONDS = 60
CLEANUP_BACKOFF_CAP_SECONDS = 900
CLEANUP_DETAIL_RETENTION_DAYS = 30
COUNTERS = frozenset({
    'automatic_attempts_reserved', 'manual_attempts_reserved', 'cleanup_failed', 'absence_verified',
    'quarantine_entered', 'manual_resolved', 'late_reschedules_after_quarantine',
    'details_compacted_unresolved', 'details_compacted_resolved', 'manual_record_restored',
    'shutdown_deferred',
})
logger = logging.getLogger(__name__)


def cleanup_backoff(attempt: int) -> int:
    """Return the post-attempt delay; eight attempts start at 0,60,180,...,3600 seconds."""
    if not 1 <= attempt <= MAX_CLEANUP_ATTEMPTS:
        raise ValueError('Invalid cleanup attempt number')
    return min(CLEANUP_BACKOFF_BASE_SECONDS * 2 ** (attempt - 1), CLEANUP_BACKOFF_CAP_SECONDS)


def _count(db, name: str, amount: int = 1):
    if name not in COUNTERS or amount < 0:
        raise ValueError('Invalid aggregate cleanup counter')
    if amount:
        db.execute('''INSERT INTO voice_cleanup_counters(name,value) VALUES (%s,%s)
                      ON CONFLICT(name) DO UPDATE SET value=voice_cleanup_counters.value+EXCLUDED.value''',
                   (name, amount))


def _disposition(db, room: str, value: str) -> bool:
    """Retain only a fixed-size denial disposition on the existing permanent UUID fence."""
    match = re.fullmatch(r'gsm-([0-9a-f]{32})', room)
    if match is None:
        return False
    return bool(db.execute('UPDATE voice_session_ids SET cleanup_disposition=%s WHERE id=%s',
                           (value, UUID(hex=match[1]))).rowcount)


def _compacted_disposition(db, room: str):
    match = re.fullmatch(r'gsm-([0-9a-f]{32})', room)
    if match is None:
        return None
    fence = row(db, 'SELECT cleanup_disposition FROM voice_session_ids WHERE id=%s', UUID(hex=match[1]))
    return fence['cleanup_disposition'] if fence else None


def media_port():
    """Construct the production port; tests replace this factory."""
    return LiveKitMedia()


def stale():
    return GsmError(409, 'VOICE_OWNER_STALE', 'Refresh the call and acquire a current voice session.', 'RESYNC')


def owner_for(db, call):
    return row(db, 'SELECT * FROM call_voice_owners WHERE call_id=%s', call['id'])


def _live(owner):
    instant = now()
    return owner and owner['active'] and owner['lease_expires_at'] > instant


def enabled():
    """Require explicit transport opt-in in every supported environment."""
    settings = get_settings()
    return settings.livekit_production_enabled or (settings.app_env in {'development', 'test'} and settings.gsm_livekit_enabled)


def require_ws(db, call, *, human_relay=False):
    """Keep the AI transport pin while admitting the authorized human phase."""
    owner = owner_for(db, call)
    if owner and owner['transport'] == 'LIVEKIT':
        # A ticket caller must already have checked the accepted invitation.
        # Keep the revoked RTC row for cleanup, UUID fencing and the next AI generation.
        if human_relay and call['status'] == 'HUMAN_ACTIVE' and not owner['active']:
            return
        raise stale()


def consent_qa_enabled():
    settings = get_settings()
    return (settings.app_env == 'test' and enabled() and settings.gsm_livekit_pipeline_qa
            and settings.gsm_livekit_consent_qa)


def native_graph_qa_enabled():
    settings = get_settings()
    return (settings.app_env == 'test' and enabled() and settings.gsm_livekit_pipeline_qa
            and settings.gsm_livekit_native_graph_qa and settings.gsm_livekit_baseline_mode == 'vietnote')


def consent_enabled():
    return get_settings().livekit_production_enabled or consent_qa_enabled()


def native_graph_enabled():
    return get_settings().livekit_production_enabled or native_graph_qa_enabled()


def native_booking_enabled():
    return native_graph_enabled() and consent_enabled()


def require_native_graph_owner(db, call, session_id):
    owner = owner_for(db, call)
    if (not native_graph_enabled() or not _live(owner) or owner['transport'] != 'LIVEKIT'
            or call['status'] != 'ACTIVE' or owner['owner_id'] != session_id
            or owner['actor_id'] != call['customer_id'] or owner['dispatch_state'] != 'READY'
            or owner['interrupt_requested']):
        raise stale()


def require_rtc_consent(db, call, session_id):
    """Check the live QA generation with the call row locked by the caller."""
    owner = owner_for(db, call)
    if (not consent_qa_enabled() or native_graph_qa_enabled() or not _live(owner) or owner['transport'] != 'LIVEKIT'
            or owner['owner_id'] != session_id or owner['actor_id'] != call['customer_id']
            or owner['dispatch_state'] != 'READY' or owner['interrupt_requested']):
        raise stale()


def pin_ws(db, call, actor):
    """Pin the transport on ticket issuance without changing the WS audio epoch or lifecycle."""
    if not enabled() or call['voice_mode'] != 'LIVE' or actor['role'] != 'CUSTOMER':
        return
    owner_id = uuid4()
    expiry = now()
    inserted = db.execute(
        """INSERT INTO call_voice_owners(call_id,actor_id,transport,owner_id,generation,
                    active,lease_expires_at,worker_expires_at)
               VALUES (%s,%s,'WS',%s,1,false,%s,%s) ON CONFLICT(call_id) DO NOTHING""",
        (call['id'], actor['id'], owner_id, expiry, expiry),
    )
    if inserted.rowcount:
        db.execute('INSERT INTO voice_session_ids(id,call_id) VALUES (%s,%s)', (owner_id, call['id']))


def _bump(db, call):
    call['audio_epoch'] += 1
    call['state_snapshot']['audio_state'] = 'IDLE'
    save_call(db, call)
    emit_call_state(db, call)


def revoke(db, call):
    """Fence immediately and enqueue remote cleanup in the lifecycle transaction."""
    owner = owner_for(db, call)
    if not owner or not owner['active']:
        return
    if owner['room_name']:
        enqueue_cleanup(db, owner['room_name'], uncertain=owner['dispatch_state'] in {'SENDING', 'UNKNOWN'})
    db.execute("UPDATE call_voice_owners SET active=false,dispatch_state='CLOSED' WHERE call_id=%s", (call['id'],))


def enqueue_cleanup(db, room, *, uncertain=False):
    """Rescheduling invalidates an in-flight cleanup claim so late create cannot lose its cleanup."""
    fenced = _compacted_disposition(db, room) is not None
    instant = now()
    queued = db.execute('''INSERT INTO voice_room_cleanup(room_name,uncertain,not_before,quarantined_at,
                          automation_attempts,attempts) VALUES (%s,%s,%s,%s,%s,%s)
                  ON CONFLICT(room_name) DO UPDATE SET
                  not_before=GREATEST(voice_room_cleanup.not_before,EXCLUDED.not_before),claim_id=NULL,claim_until=NULL,
                  last_outcome='RESCHEDULED',resolved_at=NULL,
                  uncertain=voice_room_cleanup.uncertain OR EXCLUDED.uncertain
                  RETURNING quarantined_at''',
                        (room, uncertain, instant, instant if fenced else None, 8 if fenced else 0, 8 if fenced else 0)).fetchone()
    if queued['quarantined_at'] is not None:
        _count(db, 'late_reschedules_after_quarantine')
        _disposition(db, room, 'QUARANTINED')


def reserve(db, actor, call_id, body):
    """Reserve a new RTC generation or replay the same active request UUID."""
    require_role(actor, 'CUSTOMER')
    call = get_call(db, actor, call_id, lock=True)
    if not enabled():
        raise unavailable()
    configured()
    if call['status'] != 'ACTIVE' or call['voice_mode'] != 'LIVE':
        raise GsmError(409, 'CALL_NOT_ACTIVE', 'RTC requires an active live customer call.')
    owner = owner_for(db, call)
    if owner and owner['transport'] != 'LIVEKIT':
        raise stale()
    if owner and owner['owner_id'] == body.request_id:
        if not _live(owner):
            raise stale()
        return owner
    if row(db, 'SELECT id FROM voice_session_ids WHERE id=%s', body.request_id):
        raise stale()
    check_revision(call, {'expected_context_revision': body.expected_context_revision})
    if call['audio_epoch'] != body.expected_audio_epoch:
        raise stale()
    if body.previous_session_id is not None and (not owner or owner['owner_id'] != body.previous_session_id):
        raise stale()
    if _live(owner) and body.previous_session_id != owner['owner_id']:
        raise stale()
    revoke(db, call)
    _bump(db, call)  # Invalidates pre-existing unowned WS turns/tickets too.
    db.execute('INSERT INTO voice_session_ids(id,call_id) VALUES (%s,%s)', (body.request_id, call_id))
    expiry = now() + timedelta(seconds=LEASE_SECONDS)
    return row(db, """INSERT INTO call_voice_owners(call_id,actor_id,transport,owner_id,generation,
                   lease_expires_at,worker_expires_at,room_name,agent_name)
                   VALUES (%s,%s,'LIVEKIT',%s,1,%s,%s,%s,%s)
                   ON CONFLICT(call_id) DO UPDATE SET owner_id=EXCLUDED.owner_id,
                   generation=call_voice_owners.generation+1,active=true,
                   lease_expires_at=EXCLUDED.lease_expires_at,worker_expires_at=EXCLUDED.worker_expires_at,
                   room_name=EXCLUDED.room_name,dispatch_state='PENDING',dispatch_id=NULL,
                   dispatch_started_at=NULL,interrupt_requested=false,interrupt_applied=false,
                   agent_name=EXCLUDED.agent_name RETURNING *""",
               call_id, actor['id'], body.request_id, expiry, expiry, 'gsm-' + body.request_id.hex,
               configured().gsm_livekit_agent_name)


def _current(db, actor, call_id, session_id):
    call = get_call(db, actor, call_id, lock=True)
    owner = owner_for(db, call)
    if (call['status'] != 'ACTIVE' or not _live(owner) or owner['transport'] != 'LIVEKIT'
            or owner['owner_id'] != session_id or owner['actor_id'] != actor['id']):
        raise stale()
    return call, owner


def dispatch_once(actor, call_id, session_id, *, captions=False):
    """Never repeat an uncertain remote create, even across process restart."""
    with connect() as db:
        _, owner = _current(db, actor, call_id, session_id)
        if owner['dispatch_state'] == 'READY':
            return
        if owner['dispatch_state'] != 'PENDING':
            _retire_dispatch(db, owner)
            db.commit()
            raise GsmError(503, 'VOICE_DISPATCH_UNCERTAIN', 'Reconnect with a new session generation.', 'RESYNC')
        db.execute("UPDATE call_voice_owners SET dispatch_state='SENDING',dispatch_started_at=now() WHERE call_id=%s",
                   (call_id,))
    try:
        dispatch_id = media_port().dispatch({**owner, 'caption_enabled': True} if captions else owner)
    except Exception:
        with connect() as db:
            _retire_dispatch(db, owner)
        logger.warning('voice session dispatch outcome uncertain; generation retired')
        raise GsmError(503, 'VOICE_DISPATCH_UNCERTAIN', 'Reconnect with a new session generation.', 'RESYNC') from None
    with connect() as db:
        try:
            _current(db, actor, call_id, session_id)
        except GsmError:
            # A concurrent handoff/end may have cleaned up before create returned.
            enqueue_cleanup(db, owner['room_name'])
            db.commit()
            raise
        db.execute("UPDATE call_voice_owners SET dispatch_state='READY',dispatch_id=%s WHERE call_id=%s",
                   (dispatch_id, call_id))


def _retire_dispatch(db, original):
    call = row(db, 'SELECT * FROM call_sessions WHERE id=%s FOR UPDATE', original['call_id'])
    owner = owner_for(db, call) if call else None
    if owner and owner['owner_id'] == original['owner_id'] and owner['active']:
        db.execute("UPDATE call_voice_owners SET dispatch_state='UNKNOWN' WHERE call_id=%s", (call['id'],))
        revoke(db, call)
        _bump(db, call)
    enqueue_cleanup(db, original['room_name'], uncertain=True)


def describe(call, owner):
    if owner['dispatch_state'] != 'READY':
        raise GsmError(503, 'VOICE_DISPATCH_PENDING', 'Wait for dispatch acknowledgement.', 'RETRY_SAME_REQUEST', True)
    if any(not isinstance(owner.get(key), str) or not owner[key].strip() for key in ('dispatch_id', 'agent_name')):
        raise stale()
    return {'contract_version': 'livekit-session-0.1', 'transport': 'LIVEKIT', 'call_session_id': call['id'],
            'session_id': owner['owner_id'], 'generation': owner['generation'], 'room_name': owner['room_name'],
            'participant_identity': participant_identity(owner), 'lease_expires_at': owner['lease_expires_at'],
            'context_revision': call['context_revision'], 'audio_epoch': call['audio_epoch'],
            'dispatch_id': owner['dispatch_id'], 'controller': 'AGENT', 'consent_enabled': consent_enabled(),
            'interrupt_requested': owner['interrupt_requested'], 'interrupt_applied': owner['interrupt_applied'],
            'agent_name': owner['agent_name'], 'agent_identity': 'qa-agent-' + owner['dispatch_id']}


def credentials(db, actor, call_id, session_id):
    call, owner = _current(db, actor, call_id, session_id)
    if owner['dispatch_state'] != 'READY':
        raise stale()
    token, expires = signed_token({'room': owner['room_name'], 'roomJoin': True, 'canPublish': True,
                                  'canSubscribe': True, 'canPublishData': False,
                                  'canPublishSources': ['microphone'], 'canUpdateOwnMetadata': False},
                                 identity=participant_identity(owner))
    return {**describe(call, owner), 'server_url': configured().gsm_livekit_url,
            'participant_token': token, 'expires_at': expires}


def heartbeat(db, actor, call_id, session_id):
    require_role(actor, 'CUSTOMER')
    call, owner = _current(db, actor, call_id, session_id)
    owner['lease_expires_at'] = now() + timedelta(seconds=LEASE_SECONDS)
    db.execute('UPDATE call_voice_owners SET lease_expires_at=%s WHERE call_id=%s',
               (owner['lease_expires_at'], call_id))
    return describe(call, owner)


def release(db, actor, call_id, session_id):
    require_role(actor, 'CUSTOMER')
    call = get_call(db, actor, call_id, lock=True)
    owner = owner_for(db, call)
    if not owner or owner['owner_id'] != session_id or owner['transport'] != 'LIVEKIT':
        raise stale()
    if owner['active']:
        revoke(db, call)
        _bump(db, call)


_DUE = """v.active AND v.transport='LIVEKIT' AND (v.lease_expires_at<=now() OR c.status<>'ACTIVE'
          OR (v.dispatch_state='SENDING' AND v.dispatch_started_at<now()-interval '10 seconds'))"""


def lease_sweep_once():
    """Fence abandoned calls without remote I/O; one poisoned call cannot roll back the others."""
    with connect() as db:
        candidates = db.execute(f'''SELECT c.id FROM call_sessions c JOIN call_voice_owners v ON v.call_id=c.id
                                   WHERE {_DUE} ORDER BY v.last_sweep_at NULLS FIRST,c.id LIMIT 64''').fetchall()
    for candidate in candidates:
        try:
            with connect() as db:
                call = row(db, f'''SELECT c.* FROM call_sessions c JOIN call_voice_owners v ON v.call_id=c.id
                                   WHERE c.id=%s AND {_DUE} FOR UPDATE OF c SKIP LOCKED''', candidate['id'])
                if call is None:
                    continue
                try:
                    with db.transaction():
                        revoke(db, call)
                        _bump(db, call)
                except Exception:
                    logger.warning('voice session lease row failed; isolated for retry')
                # Commit a scheduling stamp even after the savepoint rolls back a poisoned call.
                db.execute('UPDATE call_voice_owners SET last_sweep_at=now() WHERE call_id=%s', (call['id'],))
        except Exception:
            logger.warning('voice session lease row storage failed; continuing other calls')
    compact_cleanup_once()


def cleanup_once(*, stop_event: Event | None = None):
    """Fairly claim a bounded batch, committing before every remote operation."""
    for _ in range(8):
        if stop_event is not None and stop_event.is_set():
            return
        claim_id = uuid4()
        instant = now()
        with connect() as db:
            exhausted = db.execute('''UPDATE voice_room_cleanup SET quarantined_at=%s,claim_id=NULL,claim_until=NULL
                          WHERE quarantined_at IS NULL AND automation_attempts>=%s
                          AND (claim_until IS NULL OR claim_until<=%s) RETURNING room_name''',
                                   (instant, MAX_CLEANUP_ATTEMPTS, instant)).fetchall()
            for exhausted_row in exhausted:
                _disposition(db, exhausted_row['room_name'], 'QUARANTINED')
            _count(db, 'quarantine_entered', len(exhausted))
            entry = db.execute('''UPDATE voice_room_cleanup SET claim_id=%s,claim_until=%s,
                                  not_before=%s+make_interval(secs=>LEAST(60*power(2,automation_attempts),900)::integer),
                                  attempts=attempts+1,automation_attempts=automation_attempts+1
                                  WHERE room_name=(SELECT room_name FROM voice_room_cleanup
                                  WHERE not_before<=%s AND (claim_until IS NULL OR claim_until<=%s)
                                  AND quarantined_at IS NULL AND automation_attempts<%s
                                  ORDER BY not_before,room_name LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING *''',
                               (claim_id, instant + timedelta(seconds=60), instant, instant, instant,
                                MAX_CLEANUP_ATTEMPTS)).fetchone()
            if entry:
                _count(db, 'automatic_attempts_reserved')
        if not entry:
            break
        if stop_event is not None and stop_event.is_set():
            with connect() as db:
                _count(db, 'shutdown_deferred')
            return  # The reserved claim remains recoverable; no unreserved operation is started.
        # No database lock or transaction survives the remote call.
        failed = False
        try:
            media_port().cleanup(entry['room_name'])
        except Exception:
            failed = True
            logger.warning('voice session cleanup failed; durable retry scheduled')
        with connect() as db:
            if failed or entry['uncertain']:
                finished = now()
                updated = db.execute('''UPDATE voice_room_cleanup SET claim_id=NULL,claim_until=NULL,
                              last_checked_at=%s,last_outcome=%s,
                              quarantined_at=CASE WHEN automation_attempts>=%s THEN %s ELSE NULL END,
                              not_before=GREATEST(not_before,%s) WHERE room_name=%s AND claim_id=%s
                              RETURNING quarantined_at''',
                           (finished, 'FAILED' if failed else 'REMOVED', MAX_CLEANUP_ATTEMPTS, finished,
                            finished + timedelta(seconds=cleanup_backoff(entry['automation_attempts'])),
                            entry['room_name'], claim_id)).fetchone()
                if updated and updated['quarantined_at']:
                    _count(db, 'quarantine_entered')
                    _disposition(db, entry['room_name'], 'QUARANTINED')
            else:
                updated = db.execute('DELETE FROM voice_room_cleanup WHERE room_name=%s AND claim_id=%s RETURNING room_name',
                                     (entry['room_name'], claim_id)).fetchone()
            if updated:
                _count(db, 'cleanup_failed' if failed else 'absence_verified')
            if stop_event is not None and stop_event.is_set():
                _count(db, 'shutdown_deferred')
                return


def _restore_manual_record(db, room):
    """Rehydrate only an existing compact denial record; never restart automated work."""
    match = re.fullmatch(r'gsm-([0-9a-f]{32})', room)
    if match is None:
        return
    restored = db.execute('''INSERT INTO voice_room_cleanup(room_name,uncertain,automation_attempts,attempts,
                            quarantined_at,last_outcome)
                            SELECT %s,true,8,8,%s,'RESCHEDULED' FROM voice_session_ids s
                            WHERE s.id=%s AND s.cleanup_disposition IS NOT NULL
                            AND NOT EXISTS(SELECT 1 FROM call_voice_owners v WHERE v.room_name=%s AND v.active)
                            ON CONFLICT(room_name) DO NOTHING''',
                         (room, now(), UUID(hex=match[1]), room)).rowcount
    _count(db, 'manual_record_restored', restored)


def recheck_quarantined(room, *, resolve=False):
    """Perform one explicit operational recheck, retaining quarantine and every ownership fence."""
    claim_id = uuid4()
    with connect() as db:
        _restore_manual_record(db, room)
        entry = db.execute('''UPDATE voice_room_cleanup q SET claim_id=%s,claim_until=%s,
                              attempts=attempts+1,manual_rechecks=manual_rechecks+1
                              WHERE q.room_name=%s AND q.quarantined_at IS NOT NULL
                              AND (q.claim_until IS NULL OR q.claim_until<=%s)
                              AND NOT EXISTS(SELECT 1 FROM call_voice_owners v WHERE v.room_name=q.room_name AND v.active)
                              RETURNING q.*''', (claim_id, now() + timedelta(seconds=60), room, now())).fetchone()
        if entry:
            _count(db, 'manual_attempts_reserved')
    if entry is None:
        raise stale()
    failed = False
    try:
        media_port().cleanup(room)
    except Exception:
        failed = True
        logger.warning('voice session quarantine recheck failed; fence retained')
    with connect() as db:
        updated = db.execute('''UPDATE voice_room_cleanup SET claim_id=NULL,claim_until=NULL,
                                last_checked_at=%s,last_outcome=%s,
                                resolved_at=CASE WHEN %s THEN %s ELSE NULL END
                                WHERE room_name=%s AND claim_id=%s RETURNING manual_rechecks,resolved_at''',
                             (now(), 'FAILED' if failed else 'REMOVED', resolve and not failed,
                              now(), room, claim_id)).fetchone()
        if updated:
            _count(db, 'cleanup_failed' if failed else 'absence_verified')
            if updated['resolved_at'] is not None and entry['resolved_at'] is None:
                _count(db, 'manual_resolved')
            _disposition(db, room, 'RESOLVED' if updated['resolved_at'] is not None else 'QUARANTINED')
    return {'checked': updated is not None, 'removed': not failed, 'quarantined': True,
            'manual_rechecks': updated['manual_rechecks'] if updated else None,
            'resolved': bool(updated and updated['resolved_at'])}


def compact_cleanup_once():
    """Bound operational detail retention while preserving the existing immutable application fence."""
    instant = now()
    with connect() as db:
        entries = db.execute('''SELECT q.* FROM voice_room_cleanup q
                                WHERE q.quarantined_at<=%s AND (q.claim_until IS NULL OR q.claim_until<=%s)
                                AND NOT EXISTS(SELECT 1 FROM call_voice_owners v WHERE v.room_name=q.room_name AND v.active)
                                ORDER BY q.quarantined_at,q.room_name LIMIT 64 FOR UPDATE SKIP LOCKED''',
                             (instant - timedelta(days=CLEANUP_DETAIL_RETENTION_DAYS), instant)).fetchall()
        for entry in entries:
            state = 'RESOLVED' if entry['resolved_at'] else 'QUARANTINED'
            if _disposition(db, entry['room_name'], state):
                db.execute('DELETE FROM voice_room_cleanup WHERE room_name=%s', (entry['room_name'],))
                _count(db, 'details_compacted_resolved' if entry['resolved_at'] else 'details_compacted_unresolved')


def cleanup_metrics():
    """Return only fixed aggregate labels/counts; never room, session, actor, provider or credential data."""
    with connect() as db:
        counters = {name: 0 for name in sorted(COUNTERS)}
        counters.update({entry['name']: entry['value'] for entry in db.execute('SELECT * FROM voice_cleanup_counters')})
        rows = row(db, '''SELECT count(*) FILTER(WHERE quarantined_at IS NULL) AS pending,
                         count(*) FILTER(WHERE quarantined_at IS NULL AND claim_until>%s) AS in_flight,
                         count(*) FILTER(WHERE quarantined_at IS NOT NULL AND resolved_at IS NULL) AS quarantined_unresolved,
                         count(*) FILTER(WHERE resolved_at IS NOT NULL) AS quarantined_resolved,
                         count(*) FILTER(WHERE quarantined_at<=%s) AS retention_overdue
                         FROM voice_room_cleanup''', now(), now() - timedelta(days=CLEANUP_DETAIL_RETENTION_DAYS))
    return {'counters': counters, 'rows': rows}


def reconcile_once():
    """Deterministic operations/test helper; runtime schedules these independently."""
    lease_sweep_once()
    cleanup_once()


async def _supervise(cycle, name):
    while True:
        try:
            await asyncio.to_thread(cycle)
        except Exception:
            logger.warning('voice session %s failed; retrying next cycle', name)
        await asyncio.sleep(.5)


async def run_periodically():
    """Keep lease fencing responsive while remote cleanup blocks; cancellation reaches both loops."""
    stop = Event()
    try:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(_supervise(lease_sweep_once, 'lease sweep'))
            tasks.create_task(_supervise(lambda: cleanup_once(stop_event=stop), 'cleanup'))
    finally:
        stop.set()  # An in-flight sync operation may finish; it cannot start another room after shutdown.


def main():
    """Trusted-host, explicit one-shot quarantine recheck; no public API or permission restoration."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description='Inspect and recheck an already quarantined RTC room once.')
    parser.add_argument('action', choices=['recheck', 'resolve', 'metrics'])
    parser.add_argument('room', nargs='?')
    args = parser.parse_args()
    if args.action != 'metrics' and args.room is None:
        parser.error('An opaque quarantined room is required.')
    try:
        data = cleanup_metrics() if args.action == 'metrics' else recheck_quarantined(args.room, resolve=args.action == 'resolve')
        print(json.dumps(data))
    except Exception:
        print(json.dumps({'error': 'RECHECK_UNAVAILABLE', 'fence_retained': True}))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
