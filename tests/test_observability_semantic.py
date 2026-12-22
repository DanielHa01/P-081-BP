"""QA semantic telemetry: gating, grants, redaction, bounds, hooks and failure isolation."""

import asyncio
import dataclasses
import hmac
import json
import os
import time
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from src.gsm.auth import GsmError
from src.observability import runtime as observability
from src.observability import semantic
from src.observability import worker as worker_telemetry
from src.observability.events import Spool
from src.services.voice_booking import timing
from src.services.voice_booking.gsm_turns import Presentation, VoiceReply
from src.services.voice_booking.native_dialogue import NativeDialogue

KEY = hmac.digest(b'k' * 32, b'gsm08:observability-reference:v1', 'sha256')
RELEASE = 'a' * 40


def marker(call_id, *, key=KEY, skew=0):
    stamp = str(int(time.time()) + skew)
    return f"{stamp}.{hmac.digest(key, b'synthetic:' + call_id.bytes + stamp.encode(), 'sha256').hex()}"


def settings(directory, **over):
    base = dict(gsm_obs_semantic_debug=True, gsm_obs_enabled=True, app_env='test', gsm_obs_environment='qa',
                gsm_obs_spool_directory=str(directory), gsm_obs_gcp_project='')
    base.update(over)
    return SimpleNamespace(**base)


def drain(chan):
    assert chan.sink.flush(5), 'the writer did not finish in time'


def read(chan):
    drain(chan)
    path = chan.sink.path
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []


@pytest.fixture
def qa(tmp_path):
    chan = semantic.configure(settings(tmp_path), release=RELEASE, key=KEY)
    assert chan is not None
    yield chan
    semantic.shutdown()


@pytest.fixture
def granted(qa):
    call, session = uuid4(), uuid4()
    assert qa.mint(call, session, marker(call))
    token = semantic.set_grant(qa.lookup(call, session))
    ids = semantic.set_ids(call, None, None)
    yield qa, call, session
    semantic.reset_ids(ids)
    semantic.reset_grant(token)


# --- gating and grants -----------------------------------------------------------------------------
def test_disabled_by_default_and_refused_outside_isolated_qa(tmp_path):
    assert semantic.configure(settings(tmp_path, gsm_obs_semantic_debug=False), release=RELEASE, key=KEY) is None
    for bad in ({'app_env': 'production'}, {'app_env': 'development'}, {'gsm_obs_environment': 'pilot'},
                {'gsm_obs_enabled': False}):
        assert semantic.configure(settings(tmp_path, **bad), release=RELEASE, key=KEY) is None
        assert semantic.channel() is None
        assert not (tmp_path / 'semantic.jsonl').exists()
    assert semantic.emit('stt.final', transcript='x') is False


def test_no_grant_means_no_content_even_with_channel(qa):
    assert semantic.emit('stt.final', transcript='xin chào', generation=1) is False
    assert read(qa) == []


def test_grant_requires_valid_call_bound_unexpired_marker(qa):
    call, session = uuid4(), uuid4()
    assert not qa.mint(call, session, '')
    assert not qa.mint(call, session, marker(uuid4()))                  # another call
    assert not qa.mint(call, session, marker(call, skew=-400))          # expired
    assert not qa.mint(call, session, marker(call, key=b'x' * 32))      # wrong key
    assert qa.mint(call, session, marker(call))
    assert qa.lookup(call, session) is not None
    assert qa.lookup(call, uuid4()) is None                             # grant is per RTC session
    assert qa.lookup(uuid4(), session) is None                          # and per call
    qa.revoke(call, session)
    assert qa.lookup(call, session) is None


def test_revoked_or_expired_grant_stops_content_immediately(qa):
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    grant = qa.lookup(call, session)
    token = semantic.set_grant(grant)
    try:
        assert semantic.emit('stt.final', transcript='một', generation=1)
        qa.revoke(call, session)
        assert not semantic.emit('stt.final', transcript='hai', generation=2)   # same context, now revoked
        grant.revoked, grant.deadline = False, time.monotonic() - 1
        assert not semantic.emit('stt.final', transcript='ba', generation=3)    # expired
    finally:
        semantic.reset_grant(token)
    assert [r['payload']['transcript'] for r in read(qa)] == ['một']


def test_authenticated_call_binds_marker_or_session_grant_and_clears_after(qa):
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    assert not semantic.granted()
    with observability.authenticated_call(call, '', session):
        assert semantic.granted()
    assert not semantic.granted()
    with observability.authenticated_call(call, '', uuid4()):      # other session of the same call
        assert not semantic.granted()
    with observability.authenticated_call(call, marker(call)):     # connection-scoped (WebSocket host)
        assert semantic.granted()
    with observability.authenticated_call(call, ''):
        assert not semantic.granted()


def test_grant_propagates_to_worker_threads_and_not_to_other_sessions(qa):
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))

    async def run():
        with observability.authenticated_call(call, '', session):
            inside = await asyncio.to_thread(semantic.granted)
        outside = await asyncio.to_thread(semantic.granted)
        return inside, outside

    assert asyncio.run(run()) == (True, False)


# --- redaction, bounds, allowlists -------------------------------------------------------------------
def test_secrets_pii_and_binary_are_redacted_in_a_granted_session(granted):
    qa, _, _ = granted
    jwt = 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnop'
    text = (f'token {jwt} Bearer abcdefghijklmnopqrstuv key sk-abcdefghijklmnopqrstuv0123 '
            'mail a.b@example.com sđt 0912 345 678 thẻ 4111111111111111 '
            'url https://user:pw123@host.example/x toạ độ 10.776889, 106.700806 ' + 'A' * 200)
    semantic.emit('stt.final', transcript=text, generation=1)
    semantic.emit('tool.call', name='search_address', arguments={'Authorization': 'Bearer zzz', 'api_key': 'k',
                  'nested': {'password': 'p', 'ok': 'giữ lại'}, 'audio': b'\x00\x01' * 5000},
                  result={'session_token': 'abc', 'label': 'Phố Huế'})
    rows = read(qa)
    blob = json.dumps(rows, ensure_ascii=False)
    for secret in (jwt, 'abcdefghijklmnopqrstuv', 'sk-abc', 'a.b@example.com', '0912 345 678', '4111111111111111',
                   'pw123', 'zzz', '"k"', '"p"', 'abc"'):
        assert secret not in blob
    transcript = rows[0]['payload']['transcript']
    assert '10.776889, 106.700806' not in transcript
    assert '[REDACTED:coordinates]' in transcript
    assert {'jwt', 'bearer', 'api_key', 'email', 'phone', 'digits', 'url_credential', 'blob'} <= set(rows[0]['redacted'])
    call = rows[1]['payload']
    assert call['arguments']['audio'] == {'_bytes': 10000}  # never raw audio
    assert call['arguments']['nested']['ok'] == 'giữ lại' and call['result']['label'] == 'Phố Huế'
    assert call['arguments']['Authorization'] == '[REDACTED:key]'
    assert semantic.emit('tool.call', name='profile', result={
        'otp': 729485, 'pcm_s16le_base64': 'c21hbGw=', 'email': 'masked', 'customer_name': 'Private Can ary',
    })
    assert all(value == '[REDACTED:key]' for value in read(qa)[-1]['payload']['result'].values())


def test_unknown_events_and_fields_are_dropped(granted):
    qa, _, _ = granted
    assert not semantic.emit('made.up.event', x=1)
    assert semantic.emit('stt.final', transcript='ok', generation=1, secret_field='x', unexpected='y')
    rows = read(qa)
    assert len(rows) == 1 and set(rows[0]['payload']) == {'transcript', 'generation'}
    assert qa.stats()['dropped_unknown'] == 1


def test_truncation_is_explicit_and_every_record_fits_the_cap(granted):
    qa, _, _ = granted
    hostile = '"\\\n\U0001f600é' * 6000
    assert semantic.emit('tool.call', name='x', arguments={'a': hostile, 'b': hostile}, result=[hostile] * 50)
    row = read(qa)[0]
    assert row['truncated'] and len(json.dumps(row, ensure_ascii=False).encode()) <= semantic.MAX_RECORD_BYTES
    assert qa.stats()['spool_dropped'] == 0


def test_parts_reassemble_and_flag_the_final_cut(granted):
    qa, _, _ = granted
    text = 'lời thoại thử nghiệm ' * 250
    semantic.emit_parts('llm.response', 'raw', text, attempt_id='a1')
    semantic.emit_parts('llm.response', 'raw', 'Z ' * 10000, attempt_id='a2')
    rows = read(qa)
    first = [r['payload'] for r in rows if r['payload']['attempt_id'] == 'a1']
    assert [p['part'] for p in first] == [1, 2, 3] and {p['parts'] for p in first} == {3}
    assert ''.join(p['raw'] for p in first) == text
    second = [r for r in rows if r['payload']['attempt_id'] == 'a2']
    assert len(second) == semantic.MAX_PARTS and second[-1]['cut'] is True        # the last real part carries the cut
    assert second[-1]['original_chars'] == 20000 and all(r['payload']['raw'] for r in second)


def test_a_secret_straddling_a_part_boundary_is_still_redacted(granted):
    qa, _, _ = granted
    secret = 'sk-' + 'abcdefghij0123456789' * 2
    text = 'lời ' * 497 + secret + ' tail'          # the part boundary (2000) falls inside the secret
    semantic.emit_parts('llm.response', 'raw', text, attempt_id='a3')
    rows = read(qa)
    joined = ''.join(r['payload']['raw'] for r in rows)
    assert 'abcdefghij0123456789' not in joined and '[REDACTED:api_key]' in joined
    assert 'api_key' in rows[0]['redacted']


def test_projection_handles_models_dataclasses_enums_and_depth():
    @dataclasses.dataclass
    class Slot:
        label: str
        _private: str = 'hidden'

    ctx = semantic._Ctx()
    deep = current = {}
    for _ in range(12):
        current['n'] = {}
        current = current['n']
    out = semantic.project({'slot': Slot('Phố Huế'), 'msg': SimpleNamespace(type='human', content='xin chào'),
                            'nan': float('nan'), 'when': UUID(int=1), 'deep': deep, 'fn': print}, ctx)
    assert out['slot'] == {'label': 'Phố Huế'} and out['msg'] == {'role': 'human', 'content': 'xin chào'}
    assert out['nan'] is None and out['fn'] == '<callable>' and '<depth>' in json.dumps(out)
    assert ctx.truncated


def test_emit_never_raises_when_the_sink_fails_or_is_full(granted, monkeypatch):
    qa, _, _ = granted

    def boom(_record):
        raise OSError('disk full')

    monkeypatch.setattr(qa.sink, 'write_deferred', boom)
    assert semantic.emit('stt.final', transcript='x', generation=1) is False
    assert qa.stats()['dropped_error'] == 1
    monkeypatch.undo()
    qa.sink.closing.set()                                                 # a closed sink drops, never raises
    assert semantic.emit('stt.final', transcript='y', generation=2) is False      # not reported as accepted
    assert qa.stats()['spool_dropped'] >= 1


# --- Spool compatibility ------------------------------------------------------------------------
def test_spool_defaults_are_unchanged_for_the_operational_channel(tmp_path):
    (tmp_path / 'operational.jsonl').touch()
    spool = Spool(tmp_path)
    spool.write({'event': 'x' * 5000})
    assert spool.dropped == 1 and spool.max_record_bytes == 4096
    spool.write({'event': 'é'})
    spool.close()
    assert '\\u00e9' in (tmp_path / 'operational.jsonl').read_text()


def test_semantic_spool_creates_an_owner_only_file_and_keeps_unicode(tmp_path):
    spool = Spool(tmp_path, channel='semantic', max_record_bytes=65536, ensure_ascii=False, create=True)
    spool.write({'text': 'Phố Huế ' * 800})
    spool.close()
    path = tmp_path / 'semantic.jsonl'
    assert 'Phố Huế' in path.read_text(encoding='utf-8') and spool.dropped == 0
    if os.name == 'posix':
        assert oct(path.stat().st_mode & 0o777) == '0o600'


# --- graph nodes ----------------------------------------------------------------------------------
def test_observed_node_runs_once_reports_io_and_diff_and_reraises(granted):
    qa, _, _ = granted
    calls = []

    def node(state):
        calls.append(1)
        state['call'].items.append('x')                      # in-place mutation, as the real graph does
        return {'decision': {'action': 'CONTINUE'}}

    state = {'turn': SimpleNamespace(), 'call': SimpleNamespace(items=[]), 'tool': print}
    state['call'] = dataclasses.make_dataclass('C', [('items', list)])([])
    wrapped = observability.observe_node('interpret', node)
    assert wrapped(state) == {'decision': {'action': 'CONTINUE'}} and calls == [1]

    def failing(_state):
        raise ValueError('original')

    with pytest.raises(ValueError, match='original'):
        observability.observe_node('booking', failing)(state)
    rows = read(qa)
    kinds = [(r['event'], r['payload'].get('node')) for r in rows]
    assert kinds == [('graph.node.input', 'interpret'), ('graph.node', 'interpret'),
                     ('graph.node.input', 'booking'), ('graph.node', 'booking')]
    done = rows[1]['payload']
    assert done['outcome'] == 'ok' and done['update'] == {'decision': {'action': 'CONTINUE'}}
    assert done['diff']['call']['after']['items'] == ['x'] and done['diff']['decision']['before'] == '<absent>'
    assert rows[3]['payload']['outcome'] == 'error' and rows[3]['payload']['error_class'] == 'ValueError'


def test_observed_node_costs_nothing_without_a_grant(qa, monkeypatch):
    monkeypatch.setattr(semantic, 'project', lambda *a, **k: pytest.fail('projected without a grant'))
    assert observability.observe_node('interpret', lambda state: {'x': 1})({'turn': 1}) == {'x': 1}


# --- LLM adapters -------------------------------------------------------------------------------
def test_deepseek_attempt_records_messages_raw_usage_latency_and_parse(granted, monkeypatch):
    from src.services.voice_booking import deepseek

    qa, _, _ = granted
    client = deepseek.DeepSeekBookingClient.__new__(deepseek.DeepSeekBookingClient)
    client.model = 'deepseek-flash'
    body = {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"action":"CONFIRM"}'}}],
            'usage': {'prompt_tokens': 11, 'completion_tokens': 3}}
    client._complete = lambda payload: deepseek.Completion(200, body)
    payload = {'response_format': {'json_schema': {'name': 'gsm_voice_turn'}},
               'messages': [{'role': 'system', 'content': 'PROMPT ' * 50},
                            {'role': 'user', 'content': 'đồng ý Bearer abcdefghijklmnopqrstuvwx'}]}
    assert client.complete(payload).status_code == 200
    assert client.complete(payload).status_code == 200                      # system prompt never exported
    semantic.parse_result('interpret', ok=True, parsed={'action': 'CONFIRM'})
    rows = read(qa)
    calls = [r['payload'] for r in rows if r['event'] == 'llm.call']
    messages = [r['payload'] for r in rows if r['event'] == 'llm.message']
    assert calls[0]['model'] == 'deepseek-flash' and calls[0]['operation'] == 'interpret'
    assert calls[0]['input_tokens'] == 11 and calls[0]['output_tokens'] == 3 and calls[0]['latency_ms'] >= 0
    assert [m.get('dedup') for m in messages if m['role'] == 'system'] == [True, True]
    assert all('content' not in m for m in messages if m['role'] == 'system')
    user = next(m for m in messages if m['role'] == 'user')
    assert 'đồng ý' in user['content'] and 'abcdefghijklmnopqrstuvwx' not in user['content']
    assert any(r['event'] == 'llm.response' and '"CONFIRM"' in r['payload']['raw'] for r in rows)
    parse = next(r['payload'] for r in rows if r['event'] == 'llm.parse')
    assert parse['ok'] and parse['attempt_id'] == calls[1]['attempt_id']
    assert 'Authorization' not in json.dumps(rows)


def test_llm_errors_and_parse_failures_record_class_not_message(granted):
    from src.services.voice_booking import deepseek

    qa, _, _ = granted
    client = deepseek.DeepSeekBookingClient.__new__(deepseek.DeepSeekBookingClient)
    client.model = 'deepseek-flash'

    def fail(_payload):
        raise TimeoutError('secret-looking sk-abcdefghijklmnopqrstuv in message')

    client._complete = fail
    payload = {'response_format': {'json_schema': {'name': 'map_candidate_judgment'}}, 'messages': []}
    with pytest.raises(TimeoutError):
        client.complete(payload)
    semantic.parse_result('map_judge', ok=False, error=ValueError('echoes the user input: 0912345678'))
    blob = json.dumps(read(qa), ensure_ascii=False)
    assert 'TimeoutError' in blob and 'ValueError' in blob
    assert 'abcdefghijklmnopqrstuv' not in blob and '0912345678' not in blob


def test_jev_attempt_records_state_questions_and_raw_answers(granted, monkeypatch):
    from src.services.voice_booking import jev

    qa, _, _ = granted
    client = jev.JevClient.__new__(jev.JevClient)
    response = SimpleNamespace(status_code=200, text='{"answers":{"decision":{"type":"choice","choice":"YES"}}}',
                               json=lambda **_: {'answers': {}, 'usage': {'input_tokens': 5, 'output_tokens': 1}})
    client._post = lambda payload: response
    client.post({'model': 'jev-1.14.0', 'state': {'utterance': 'vâng'}, 'questions': {'decision': {}}})
    rows = read(qa)
    assert any(r['event'] == 'llm.response' and '"choice":"YES"' in r['payload']['raw'] for r in rows)
    call = next(r['payload'] for r in rows if r['event'] == 'llm.call')
    assert call['provider'] == 'jev' and call['operation'] == 'consent_verifier' and call['input_tokens'] == 5


# --- detail() routing and tool calls --------------------------------------------------------------------
def test_detail_routes_to_semantic_only_under_a_grant(qa):
    call = uuid4()
    timing.detail('voice.stt_detail', transcript='không grant')
    assert read(qa) == []
    qa.mint(call, call, marker(call))
    with observability.authenticated_call(call, '', call), timing.binding(call_id=call, turn_id=uuid4()):
        timing.detail('voice.stt_detail', transcript='có grant')
        timing.detail('graph.slot_detail', outcome='accept', reason='roles_match', pickup='A', dropoff='B')
    rows = read(qa)
    assert [r['event'] for r in rows] == ['voice.stt_detail', 'graph.slot_detail']
    assert rows[0]['call_id'] == str(call) and rows[0]['turn_id'] and rows[1]['seq'] == rows[0]['seq'] + 1


# --- NativeDialogue: link records, reply, acks, revocation ---------------------------------------------
def test_native_dialogue_reports_link_reply_ack_and_revokes_on_close(qa):
    async def run():
        owner, call, scope_id = uuid4(), uuid4(), uuid4()
        qa.mint(call, scope_id, marker(call))

        class Graph:
            def discard_playback(self, call_id):
                pass

            def run(self, turn):
                return VoiceReply('Hai điểm đúng không?', Presentation(3, {'purpose': 'ROUTE'}))

            def close(self, call_id):
                pass

        state = dict(audio_epoch=2, context_revision=3, consent_enabled=False, interrupt_requested=False,
                     native_graph_qa=True)
        dialogue = NativeDialogue(Graph(), call, SimpleNamespace(session_id=scope_id), owner,
                                  lambda call_id, scope: (state, owner))
        dialogue.store = SimpleNamespace(final=lambda *args: True)
        reply = await dialogue.turn(SimpleNamespace(generation=1, transcript='Tôi muốn đi Hồ Gươm', audio_epoch=2))
        response_id = UUID(reply['response_id'])
        await dialogue.playout(SimpleNamespace(response_id=response_id, interrupted=False, playback_seconds=0))
        await asyncio.to_thread(time.sleep, 0)
        stale = SimpleNamespace(session_id=scope_id, response_id=response_id, audio_epoch=9, context_revision=3)
        with pytest.raises(GsmError):
            await dialogue.browser_ack(owner, stale)
        await dialogue.close()
        assert qa.lookup(call, scope_id) is None
        return call, response_id

    call, response_id = asyncio.run(run())
    rows = read(qa)
    events = [r['event'] for r in rows]
    assert {'stt.final', 'turn.link', 'reply.sent', 'playback.ack'} <= set(events)
    link = next(r for r in rows if r['event'] == 'turn.link')
    assert link['payload']['generation'] == 1 and link['payload']['linked'] is True and link['turn_id']
    sent = next(r for r in rows if r['event'] == 'reply.sent')
    assert sent['payload']['text'] == 'Hai điểm đúng không?' and sent['response_id'] == str(response_id)
    assert sent['trace_id'] if 'trace_id' in sent else True
    acks = [r['payload'] for r in rows if r['event'] == 'playback.ack']
    assert any(a['path'] == 'browser_ack' and a['accepted'] is False for a in acks)
    assert any(a['path'] == 'playout' and a['accepted'] is True for a in acks)
    assert all(r['call_id'] == str(call) for r in rows)


def test_native_dialogue_without_a_grant_reports_nothing(qa):
    async def run():
        owner, call, scope_id = uuid4(), uuid4(), uuid4()

        class Graph:
            def discard_playback(self, call_id):
                pass

            def run(self, turn):
                return VoiceReply('xin chào', Presentation(3, {'purpose': 'ROUTE'}))

        state = dict(audio_epoch=2, context_revision=3, consent_enabled=False, interrupt_requested=False,
                     native_graph_qa=True)
        dialogue = NativeDialogue(Graph(), call, SimpleNamespace(session_id=scope_id), owner,
                                  lambda call_id, scope: (state, owner))
        dialogue.store = SimpleNamespace(final=lambda *args: True)
        await dialogue.turn(SimpleNamespace(generation=1, transcript='bí mật', audio_epoch=2))

    asyncio.run(run())
    assert read(qa) == []


# --- worker telemetry -----------------------------------------------------------------------------
def worker_with_channel(tmp_path):
    from opentelemetry.sdk.trace import TracerProvider

    sink = Spool(tmp_path, channel='worker-semantic', max_record_bytes=65536, ensure_ascii=False, create=True)
    chan = semantic.Channel(sink, producer='worker', release=RELEASE, environment='qa')
    return worker_telemetry.WorkerTelemetry(chan, TracerProvider().get_tracer('t'), None), chan


def test_worker_is_off_by_default_and_never_reads_the_raw_jsonl(monkeypatch):
    worker_telemetry.reset_for_tests()
    monkeypatch.delenv('GSM_LIVEKIT_OTEL', raising=False)
    assert worker_telemetry.get() is None
    monkeypatch.setenv('GSM_LIVEKIT_OTEL', '1')
    monkeypatch.setenv('GSM_OBS_OTLP_ENDPOINT', 'http://203.0.113.9:4318/v1/traces')   # not an allowed relay
    worker_telemetry.reset_for_tests()
    assert worker_telemetry.get() is None
    worker_telemetry.observe(SimpleNamespace(), 'final', {'text': 'x'})              # silently ignored
    worker_telemetry.reset_for_tests()


def test_worker_events_are_metadata_and_text_needs_flag_and_session_grant(tmp_path, monkeypatch):
    telemetry, chan = worker_with_channel(tmp_path)
    scope = SimpleNamespace(call_session_id=uuid4(), session_id=uuid4())
    telemetry.emit(scope, 'interim', {'generation': 2, 'text': 'chưa có grant'})
    monkeypatch.delenv('GSM_LIVEKIT_SEMANTIC_CONTENT', raising=False)
    telemetry.grant_until[str(scope.session_id)] = time.monotonic() + 30
    telemetry.emit(scope, 'interim', {'generation': 3, 'text': 'xin chào các bạn'})
    telemetry.grant_until[str(scope.session_id)] = 0
    monkeypatch.setenv('GSM_LIVEKIT_SEMANTIC_CONTENT', '1')
    telemetry.emit(scope, 'interim', {'generation': 3, 'text': 'cờ nhưng chưa có grant'})   # flag alone: denied
    telemetry.grant_until[str(scope.session_id)] = time.monotonic() + 30
    telemetry.emit(scope, 'final', {'generation': 3, 'text': 'có grant 0912345678'})
    telemetry.grant_until[str(scope.session_id)] = 0
    telemetry.emit(scope, 'final', {'generation': 4, 'text': 'grant hết hạn'})
    telemetry.grant_until[str(scope.session_id)] = time.monotonic() + 30
    telemetry.emit(scope, 'native_graph_result', {'generation': 3, 'text': 'reply text', 'response_id': 'r1',
                                                  'booking_playback': {'pcm': 'x'}})
    telemetry.emit(scope, 'not_an_event', {'x': 1})
    rows = read(chan)
    assert ['text' in r['payload'] for r in rows] == [False, True, False]
    assert all(r['payload']['text_len'] > 0 for r in rows[:4] if 'text_len' in r['payload'])
    assert '0912345678' not in json.dumps(rows) and 'reply text' not in json.dumps(rows)
    assert 'booking_playback' not in rows[-1]['payload'] and rows[-1]['payload']['response_id'] == 'r1'
    assert all(r['producer'] == 'worker' and r['call_id'] == str(scope.call_session_id)
               and r['rtc_session_id'] == str(scope.session_id) for r in rows)
    assert chan.stats()['dropped_unknown'] == 1
    chan.close()


def test_worker_records_carry_their_own_trace_ids(tmp_path):
    telemetry, chan = worker_with_channel(tmp_path)
    scope = SimpleNamespace(call_session_id=uuid4(), session_id=uuid4())
    telemetry.grant_until[str(scope.session_id)] = time.monotonic() + 30
    telemetry.emit(scope, 'vad_start', {'generation': 1})
    telemetry.emit(scope, 'native_dialogue_closed', {'code': 1008, 'reason': 'authority_or_media_lost_x'})
    rows = read(chan)
    assert all(len(r['trace_id']) == 32 and len(r['span_id']) == 16 for r in rows)
    assert rows[1]['payload']['reason'] == 'authority_or_media_lost_x'
    chan.close()


# --- production NLU / consent / judge parse hooks over the real DeepSeek transport -----------------------
def _deepseek_client(tmp_path, monkeypatch, outputs):
    from unittest.mock import Mock

    from src.services.voice_booking.deepseek import DeepSeekBookingClient

    monkeypatch.setenv('DEEPSEEK_API_KEY', 'sk-test-private-key-0123456789abcdef')
    session = Mock()
    response = session.post.return_value
    response.status_code = 200
    response.json.side_effect = [
        {'status': 'completed', 'usage': {'input_tokens': 120, 'output_tokens': 30,
                                          'input_tokens_details': {'cached_tokens': 64}},
         'output': [{'type': 'message', 'role': 'assistant',
                     'content': [{'type': 'output_text', 'text': text}]}]} for text in outputs]
    return DeepSeekBookingClient(session=session, ledger=tmp_path / 'ledger.jsonl'), session


def test_real_nlu_consent_and_judge_report_messages_raw_parsed_and_envelope(granted, tmp_path, monkeypatch):
    from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
    from src.agents.voice_address_judge import _judge
    from tests.test_api.test_gsm_voice_understanding import _BOOKING_CONTEXT, _turn_output

    qa, _, _ = granted
    client, session = _deepseek_client(tmp_path, monkeypatch, [
        json.dumps(_turn_output(evidence='Ga Hà Nội')),
        json.dumps({'pickup': {'status': 'ASSESS', 'matches': {'pickup-1': 'MATCH'}}}),
        json.dumps({'decision': 'AUTHORIZE'}),
        '{not json, Bearer abcdefghijklmnopqrstuvwxyz}',
    ])
    understand = GsmVoiceUnderstanding(client)
    assert understand('Ga Hà Nội, số điện thoại 0912345678', {})['evidence'] == 'Ga Hà Nội'
    _judge(client, {'endpoints': {'pickup': {'candidates': [{'id': 'pickup-1'}]}, 'dropoff': {'candidates': []}}})
    assert understand.verify_booking_consent('Đồng ý đặt chuyến', _BOOKING_CONTEXT) == 'AUTHORIZE'
    with pytest.raises(GsmError):
        understand.verify_booking_consent('Đồng ý', _BOOKING_CONTEXT)
    rows = read(qa)
    calls = [r['payload'] for r in rows if r['event'] == 'llm.call']
    assert [c['operation'] for c in calls] == ['interpret', 'map_judge', 'consent_verifier', 'consent_verifier']
    assert calls[0]['input_tokens'] == 120 and calls[0]['output_tokens'] == 30 and calls[0]['cached_input_tokens'] == 64
    messages = ' '.join(r['payload']['content'] for r in rows if r['event'] == 'llm.message' and r['payload']['role'] == 'user')
    assert 'Ga Hà Nội' in messages and '0912345678' not in messages          # the model saw the masked value
    parses = [r['payload'] for r in rows if r['event'] == 'llm.parse']
    assert [(p['stage'], p['ok']) for p in parses] == [
        ('interpret', True), ('map_judge', True), ('consent_verifier', True), ('consent_verifier', False)]
    assert parses[0]['parsed']['utterance_evidence'] == 'Ga Hà Nội'
    assert parses[3]['error_class'] in {'JSONDecodeError', 'ValueError'}
    raw = next(r['payload']['raw'] for r in rows if r['event'] == 'llm.response' and 'not json' in r['payload']['raw'])
    assert 'abcdefghijklmnopqrstuvwxyz' not in raw and 'Authorization' not in json.dumps(rows)
    assert 'sk-test-private-key' not in json.dumps(rows)
    assert all(p['attempt_id'] == c['attempt_id'] for p, c in zip(parses, calls, strict=True))


def test_booking_decorator_never_changes_a_result_or_an_exception(granted, monkeypatch):
    from src.services.voice_booking.gsm_backend import _observed

    @_observed('booking', 'confirm', 'CONFIRMED')
    def ok(value):
        return {'booking_code': value}

    @_observed('booking', 'confirm', 'CONFIRMED')
    def bad():
        raise GsmError(409, 'CONSENT_PROOF_REQUIRED', 'stale')

    assert ok('GSM-1') == {'booking_code': 'GSM-1'}
    with pytest.raises(GsmError):
        bad()
    qa, _, _ = granted
    monkeypatch.setattr(semantic, 'emit', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('sink exploded')))
    assert ok('GSM-2') == {'booking_code': 'GSM-2'}                    # a failing reporter changes nothing
    with pytest.raises(GsmError):
        bad()
    monkeypatch.undo()
    rows = read(qa)
    assert [(r['payload']['outcome'], r['payload'].get('error_class')) for r in rows] == [('ok', None), ('error', 'GsmError')]
    assert rows[0]['payload']['data'] == {'booking_code': 'GSM-1'}


# --- browser diagnostics endpoint -------------------------------------------------------------------------
class _Api:
    def __init__(self, monkeypatch, *, role='CUSTOMER', owns=True, native=None):
        from contextlib import contextmanager

        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from src.gsm import livekit_api

        self.api = livekit_api
        self.actor = uuid4()
        self.queries = []
        app = FastAPI()
        app.include_router(livekit_api.router)
        app.state.rtc_native_calls = {} if native is None else native

        @contextmanager
        def connect():
            yield SimpleNamespace()

        def row(_db, sql, *params):
            self.queries.append(sql.split()[0])
            return {'ok': 1} if owns else None

        monkeypatch.setattr(livekit_api, 'connect', connect)
        monkeypatch.setattr(livekit_api, 'actor_for', lambda _db, _request: {'id': self.actor, 'role': role})
        monkeypatch.setattr(livekit_api, 'row', row)
        livekit_api._DIAG_SESSIONS.clear()
        livekit_api._DIAG_TOTAL.hits.clear()
        self.client = TestClient(app)

    def post(self, call, session, events, **extra):
        return self.client.post(f'/calls/{call}/livekit/client-diagnostics',
                                json={'session_id': str(session), 'events': events, **extra})


EVENT = {'kind': 'playback', 'state': 'error', 'reason': 'not_running', 'detail_code': 'resume_not_called',
         'target': 'presentation'}


def test_diagnostics_endpoint_is_absent_unless_qa_debug_is_on(monkeypatch):
    semantic.shutdown()
    assert _Api(monkeypatch).post(uuid4(), uuid4(), [EVENT]).status_code == 404


def test_diagnostics_are_authenticated_validated_bounded_and_have_no_business_effect(qa, monkeypatch):
    api = _Api(monkeypatch)
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    ok = api.post(call, session, [EVENT, {'kind': 'audio_context', 'state': 'suspended', 'target': 'presentation'}])
    assert ok.status_code == 204 and ok.content == b''
    assert set(api.queries) == {'SELECT'}                                        # reads only, never writes
    assert api.post(call, session, [{**EVENT, 'extra': 'x'}]).status_code == 422          # closed schema
    assert api.post(call, session, [{**EVENT, 'reason': 'free text secret'}]).status_code == 422
    assert api.post(call, session, []).status_code == 422
    assert api.post(call, session, [EVENT] * 9).status_code == 422
    assert api.client.post(f'/calls/{call}/livekit/client-diagnostics', content=b'x' * 4096).status_code == 413
    rows = [r for r in read(qa) if r['event'] == 'client.diag']
    assert [r['payload']['detail_code'] for r in rows if 'detail_code' in r['payload']] == ['resume_not_called']
    assert all(r['call_id'] == str(call) for r in rows)


def test_diagnostics_reject_other_roles_and_sessions_and_never_leak_without_a_grant(qa, monkeypatch):
    call, session = uuid4(), uuid4()
    assert _Api(monkeypatch, role='AGENT').post(call, session, [EVENT]).status_code in {401, 403}
    assert _Api(monkeypatch, owns=False).post(call, session, [EVENT]).status_code == 409
    api = _Api(monkeypatch)
    assert api.post(call, session, [EVENT]).status_code == 204                   # valid, but no QA grant
    assert [r for r in read(qa) if r['event'] == 'client.diag'] == []


def test_diagnostics_are_rate_limited_per_session_and_in_total(qa, monkeypatch):
    api = _Api(monkeypatch)
    call, session = uuid4(), uuid4()
    codes = [api.post(call, session, [EVENT]).status_code for _ in range(24)]
    assert codes[:20] == [204] * 20 and set(codes[20:]) == {429}
    api.api._DIAG_SESSIONS.clear()
    api.api._DIAG_TOTAL.hits.clear()
    api.api._DIAG_TOTAL.limit = 3
    try:
        codes = [api.post(call, uuid4(), [EVENT]).status_code for _ in range(5)]
    finally:
        api.api._DIAG_TOTAL.limit = 200
    assert codes.count(429) == 2


def _live_owner(monkeypatch, live):
    from contextlib import contextmanager

    from src.gsm import livekit_api

    @contextmanager
    def connect():
        yield SimpleNamespace()

    monkeypatch.setattr(livekit_api, 'connect', connect)
    monkeypatch.setattr(livekit_api, 'row',
                        lambda *a: {'ok': 1, 'generation': live.get('generation', 1)} if live['owner'] else None)
    return livekit_api


def test_join_mints_a_session_grant_only_with_a_valid_marker_and_release_revokes_it(qa, monkeypatch):
    live = {'owner': True}
    livekit_api = _live_owner(monkeypatch, live)
    call, session = uuid4(), uuid4()
    body = SimpleNamespace(request_id=session, previous_session_id=None)
    livekit_api._grant_qa_session(call, body, SimpleNamespace(headers={}))
    assert qa.lookup(call, session) is None
    livekit_api._grant_qa_session(call, body, SimpleNamespace(headers={'x-gsm-synthetic-marker': 'garbage'}))
    assert qa.lookup(call, session) is None
    livekit_api._grant_qa_session(call, body, SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert qa.lookup(call, session) is not None
    nxt = SimpleNamespace(request_id=uuid4(), previous_session_id=session)
    livekit_api._grant_qa_session(call, nxt, SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert qa.lookup(call, session) is None and qa.lookup(call, nxt.request_id) is not None   # new owner, old grant gone
    livekit_api._revoke_qa_session(call, nxt.request_id)
    assert qa.lookup(call, nxt.request_id) is None
    # a delayed join hook that runs after the release must not grant again
    livekit_api._grant_qa_session(call, nxt, SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert qa.lookup(call, nxt.request_id) is None
    # a session that is no longer the live owner is never granted
    live['owner'] = False
    other = SimpleNamespace(request_id=uuid4(), previous_session_id=None)
    livekit_api._grant_qa_session(call, other, SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert qa.lookup(call, other.request_id) is None


def test_any_new_join_ends_earlier_grants_even_without_a_marker_or_previous_id(qa, monkeypatch):
    livekit_api = _live_owner(monkeypatch, {'owner': True})
    call, old = uuid4(), uuid4()
    qa.mint(call, old, marker(call))
    held = qa.lookup(call, old)
    # the owner's lease expired, nobody released it, and the client joins again without a marker or previous id
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=uuid4(), previous_session_id=None),
                                  SimpleNamespace(headers={}))
    assert held.revoked and qa.lookup(call, old) is None


def test_worker_grant_endpoint_needs_the_worker_credential_and_the_exact_session(qa, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    lease = {'owner': True}
    livekit_api = _live_owner(monkeypatch, lease)
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    app = FastAPI()
    app.include_router(livekit_api.router)
    monkeypatch.setattr(livekit_api, 'authorize_worker', lambda request: None)
    client = TestClient(app)
    url = f'/internal/voice/livekit/{call}/semantic-grant'
    assert client.get(url, params={'session_id': str(session)}).json()['content'] is True
    assert client.get(url, params={'session_id': str(uuid4())}).json()['content'] is False
    lease['owner'] = False                                          # the lease is gone in the database
    assert client.get(url, params={'session_id': str(session)}).json()['content'] is False
    lease['owner'] = True
    qa.revoke(call, session)
    assert client.get(url, params={'session_id': str(session)}).json()['content'] is False

    def deny(request):
        raise GsmError(401, 'UNAUTHORIZED', 'no')

    monkeypatch.setattr(livekit_api, 'authorize_worker', deny)
    assert client.get(url, params={'session_id': str(session)}).status_code == 401


def test_worker_grant_loop_withholds_content_on_denial_failure_or_cancel():
    class Response:
        def __init__(self, status, body):
            self.status, self._body = status, body

        async def json(self):
            return self._body

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class Client:
        def __init__(self, *answers):
            self.answers = list(answers)
            self.seen = []

        def get(self, url, **kwargs):
            self.seen.append((url, kwargs))
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return Response(*answer)

    async def run():
        telemetry = SimpleNamespace(grant_until={})
        loop = worker_telemetry.WorkerTelemetry.grant_loop
        client = Client((200, {'content': True}), (200, {'content': False}), OSError('down'), (500, {}))
        call, session = uuid4(), uuid4()
        states = []
        original = asyncio.sleep

        async def step(_seconds):
            states.append(telemetry.grant_until.get(str(session), 0.0) > time.monotonic())
            await original(0)
            if len(states) >= 4:
                raise asyncio.CancelledError

        worker_telemetry.asyncio.sleep = step
        try:
            with pytest.raises(asyncio.CancelledError):
                await loop(telemetry, client, 'http://127.0.0.1:8000', 'tok', call, session)
        finally:
            worker_telemetry.asyncio.sleep = original
        return states, client, telemetry

    states, client, telemetry = asyncio.run(run())
    assert states == [True, False, False, False] and telemetry.grant_until == {}   # cleaned up at the end
    url, kwargs = client.seen[0]
    assert url.endswith('/semantic-grant') and kwargs['headers'] == {'X-LiveKit-Worker-Token': 'tok'}


# --- lifespan: refusal, isolation, exporter failure ---------------------------------------------------------
def _lifespan_settings(tmp_path, port, **over):
    from pydantic import SecretStr

    base = dict(gsm_obs_enabled=True, gsm_obs_sampling_rate=.1, gsm_obs_qa_full_sample=True, gsm_obs_environment='qa',
                gsm_obs_otlp_endpoint=f'http://127.0.0.1:{port}/v1/traces', app_env='test',
                gsm_jwt_secret=SecretStr('lifespan-secret'), gsm_obs_spool_directory=str(tmp_path),
                gsm_obs_semantic_debug=True, gsm_obs_gcp_project='')
    base.update(over)
    return SimpleNamespace(**base)


@pytest.mark.parametrize('over', [{'app_env': 'development'}, {'gsm_obs_environment': 'pilot'}])
def test_lifespan_refuses_semantic_outside_qa_but_keeps_background_telemetry(tmp_path, monkeypatch, over):
    for name in ('operational', 'diagnostic'):
        (tmp_path / f'{name}.jsonl').touch()
    monkeypatch.setenv('GSM_RELEASE_SHA', 'd' * 40)
    with observability.lifespan(_lifespan_settings(tmp_path, 4318, **over)):
        assert semantic.channel() is None and observability._runtime is not None
        call = uuid4()
        with observability.authenticated_call(call, marker(call)):
            assert not semantic.granted()
    assert not (tmp_path / 'semantic.jsonl').exists()


def test_semantic_startup_failure_does_not_disable_background_telemetry(tmp_path, monkeypatch):
    for name in ('operational', 'diagnostic'):
        (tmp_path / f'{name}.jsonl').touch()
    monkeypatch.setenv('GSM_RELEASE_SHA', 'e' * 40)
    monkeypatch.setattr(semantic, 'Spool', lambda *a, **k: (_ for _ in ()).throw(PermissionError('read-only fs')))
    with observability.lifespan(_lifespan_settings(tmp_path, 4318)):
        assert semantic.channel() is None and observability._runtime is not None


def test_collector_down_never_interrupts_the_pipeline_and_semantic_records_still_land(tmp_path, monkeypatch):
    import socket

    for name in ('operational', 'diagnostic'):
        (tmp_path / f'{name}.jsonl').touch()
    monkeypatch.setenv('GSM_RELEASE_SHA', 'f' * 40)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        dead_port = probe.getsockname()[1]                      # nothing listens here
    settings_ = _lifespan_settings(tmp_path, dead_port)
    key = hmac.digest(b'lifespan-secret', b'gsm08:observability-reference:v1', 'sha256')
    call = uuid4()
    stamp = str(int(time.time()))
    token = f"{stamp}.{hmac.digest(key, b'synthetic:' + call.bytes + stamp.encode(), 'sha256').hex()}"
    started = time.perf_counter()
    with observability.lifespan(settings_):
        chan = semantic.channel()
        for index in range(20):
            turn = uuid4()
            with observability.authenticated_call(call, token), timing.binding(call_id=call, turn_id=turn), \
                    observability.voice_turn(call, turn, 0):
                assert semantic.emit('stt.final', transcript=f'lượt {index}', generation=index)
        drain(chan)
        landed = chan.stats()
    assert time.perf_counter() - started < 5                    # exporter timeouts do not stall the caller
    assert landed['emitted'] == 60 and landed['spool_dropped'] == 0
    rows = [json.loads(line) for line in (tmp_path / 'semantic.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows) == 60 and all(r['trace_id'] and r['span_id'] and r['session_ref'] for r in rows)
    for index in range(0, 60, 3):
        assert [r['event'] for r in rows[index:index + 3]] == ['turn.lifecycle', 'stt.final', 'turn.lifecycle']


def test_worker_modules_import_and_stay_silent_without_the_opentelemetry_packages():
    import subprocess
    import sys

    code = (
        "import sys\n"
        "class Block:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'opentelemetry' or name.startswith('opentelemetry.'):\n"
        "            raise ImportError('blocked ' + name)\n"
        "sys.meta_path.insert(0, Block())\n"
        "sys.path.insert(0, '.')\n"
        "from src.observability import worker, semantic\n"
        "from types import SimpleNamespace\n"
        "worker.observe(SimpleNamespace(), 'vad_start', {'generation': 1})\n"
        "assert worker.get() is None and semantic.channel() is None\n"
        "assert semantic.emit('stt.final', transcript='x') is False\n"
        "assert semantic._span_context() is None\n"
        "print('ok')\n"
    )
    done = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True, timeout=60,
                          cwd=str(__import__('pathlib').Path(__file__).resolve().parents[1]),
                          env={**os.environ, 'GSM_LIVEKIT_OTEL': ''})
    assert done.stdout.strip() == 'ok', done.stderr[-400:]


# --- review findings: grant lifetime ------------------------------------------------------------------------
def test_a_task_holding_a_grant_stops_when_it_is_revoked_by_any_path(qa):
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    held = qa.lookup(call, session)
    assert held is not None
    # a retry of the same join, a join after lease expiry with no previous id, and revoke(call) all end the old grant
    qa.mint(call, session, marker(call))
    assert held.revoked and not held.valid()
    fresh = qa.lookup(call, session)
    qa.mint(call, uuid4(), marker(call))                       # new owner of the same call, no previous_session_id
    assert fresh.revoked and qa.lookup(call, session) is None
    latest = [g for (c, _s), g in qa._grants.items() if c == call][0]
    qa.revoke(call)
    assert latest.revoked
    token = semantic.set_grant(held)
    try:
        assert semantic.emit('stt.final', transcript='late', generation=9) is False
    finally:
        semantic.reset_grant(token)
    assert read(qa) == []


def test_a_websocket_grant_ends_with_its_scope_even_for_tasks_that_outlive_it(qa):
    call = uuid4()

    async def run():
        tasks = []
        with observability.authenticated_call(call, marker(call)):
            assert semantic.granted()

            async def child():
                await asyncio.sleep(.05)
                return semantic.emit('stt.final', transcript='after the connection closed', generation=1)

            tasks.append(asyncio.create_task(child()))           # copies the context, grant included
        return await tasks[0]

    assert asyncio.run(run()) is False
    assert read(qa) == []


def test_revoke_of_a_call_also_ends_connection_scoped_grants(qa):
    call = uuid4()
    with observability.authenticated_call(call, marker(call)):
        assert semantic.granted()
        qa.revoke(call)
        assert not semantic.granted()


def test_sequence_numbers_are_monotonic_and_never_restart(granted):
    qa, _, _ = granted
    for call in range(300):                                    # more scopes than any cache could hold
        ids = semantic.set_ids(uuid4(), None, None)
        semantic.emit('stt.final', transcript='x', generation=call)
        semantic.reset_ids(ids)
    seqs = [r['seq'] for r in read(qa)]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs) == 300


# --- review findings: redaction and bounded work -------------------------------------------------------------
def test_credentials_markers_and_hashes_inside_strings_are_removed(granted):
    qa, call, _ = granted
    stamp = str(int(time.time()))
    mark = f"{stamp}.{hmac.digest(KEY, b'synthetic:' + call.bytes + stamp.encode(), 'sha256').hex()}"
    text = (f'Authorization: Bearer shorttok x-gsm-synthetic-marker {mark} '
            + json.dumps({'api_key': 'k-1', 'password': 'pw'}) + ' token=abc123 cookie: sid=zz '
            + hmac.digest(KEY, b'x', 'sha256').hex())
    semantic.emit('stt.final', transcript=text, generation=1)
    semantic.emit('tool.call', name='t', arguments={'raw': text}, result=[text])
    blob = json.dumps(read(qa), ensure_ascii=False)
    for secret in ('shorttok', mark, mark.split('.')[1], 'k-1', '"pw"', 'abc123', 'sid=zz', hmac.digest(KEY, b'x', 'sha256').hex()):
        assert secret not in blob, secret


def test_booking_codes_with_long_digit_runs_survive_redaction():
    code = 'GSM-076638C7684549DF857C2C1'
    assert semantic.scrub_text(f'Mã chuyến của bác là {code}.') == f'Mã chuyến của bác là {code}.'
    assert semantic.scrub_text('gọi 0912345678 hoặc 1234567890123') == 'gọi [REDACTED:phone] hoặc [REDACTED:digits]'


def test_hostile_input_cannot_make_redaction_or_projection_expensive():
    started = time.perf_counter()
    for hostile in ('a' * 12000 + '@', 'a' * 12000 + '@' + 'b' * 12000, ('x.' * 6000) + '@y', '0' * 50000):
        ctx = semantic._Ctx()
        semantic.project(hostile, ctx, 'x')
    assert time.perf_counter() - started < .25
    big = {'items': list(range(2_000_000)), 'set': set(range(500_000)), 'empty': {str(i): None for i in range(200_000)}}
    started = time.perf_counter()
    ctx = semantic._Ctx()
    out = semantic.project(big, ctx, 'x', sparse=True)
    assert time.perf_counter() - started < .5
    assert len(out['items']) == semantic.MAX_ITEMS and len(out['set']) <= semantic.MAX_ITEMS and ctx.truncated


def test_structured_llm_input_is_bounded_before_it_is_stringified(granted):
    qa, _, _ = granted
    started = time.perf_counter()
    semantic.emit_parts('llm.message', 'content', {'rows': [{'k': 'v' * 5000} for _ in range(5000)]}, attempt_id='a', index=0, role='user')
    assert time.perf_counter() - started < .5
    rows = read(qa)
    assert rows and all(len(json.dumps(r, ensure_ascii=False).encode()) < semantic.MAX_RECORD_BYTES for r in rows)


# --- review findings: telemetry must not change product results ----------------------------------------------
def test_without_a_grant_jev_and_deepseek_do_not_touch_the_response_body(qa):
    from unittest.mock import Mock

    from src.services.voice_booking import deepseek, jev

    client = jev.JevClient.__new__(jev.JevClient)
    response = Mock()
    response.status_code = 200
    type(response).text = property(lambda self: (_ for _ in ()).throw(OSError('decoder exploded')))
    response.json.side_effect = OSError('decoder exploded')
    client._post = lambda payload: response
    assert client.post({'model': 'jev-1.14.0', 'state': {}, 'questions': {'decision': {}}}) is response
    response.json.assert_not_called()

    ds = deepseek.DeepSeekBookingClient.__new__(deepseek.DeepSeekBookingClient)
    ds.model = 'deepseek-flash'

    class Body(dict):
        def get(self, *args, **kwargs):
            raise OSError('must not be read without a grant')

    completion = deepseek.Completion(200, Body())
    ds._complete = lambda payload: completion
    assert ds.complete({'response_format': {'json_schema': {'name': 'gsm_voice_turn'}}, 'messages': []}) is completion


def test_with_a_grant_a_failing_decoder_still_returns_the_original_response(granted):
    from unittest.mock import Mock

    from src.services.voice_booking import jev

    client = jev.JevClient.__new__(jev.JevClient)
    response = Mock()
    response.status_code = 200
    response.json.side_effect = OSError('decoder exploded')
    type(response).text = property(lambda self: (_ for _ in ()).throw(OSError('decoder exploded')))
    client._post = lambda payload: response
    assert client.post({'model': 'jev-1.14.0', 'state': {}, 'questions': {'decision': {}}}) is response


def test_parse_result_never_inherits_a_previous_attempt_or_envelope(granted):
    qa, _, _ = granted
    attempt = semantic.LlmAttempt('deepseek', 'm', 'interpret')
    attempt.request([{'role': 'user', 'content': 'x'}])
    semantic.note_envelope({'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'},
                            'usage': {'input_tokens': 7, 'output_tokens': 1}})
    attempt.response('raw', status_code=200)
    attempt.finish()
    semantic.parse_result('interpret', ok=True, parsed={'a': 1})
    semantic.parse_result('interpret', ok=False, error=ValueError('x'))        # no attempt in between
    second = semantic.LlmAttempt('deepseek', 'm', 'interpret')
    second.request([{'role': 'user', 'content': 'y'}])
    second.response('raw2', status_code=200)
    second.finish()
    rows = read(qa)
    calls = [r['payload'] for r in rows if r['event'] == 'llm.call']
    parses = [r['payload'] for r in rows if r['event'] == 'llm.parse']
    assert calls[0]['envelope'] == {'status': 'incomplete', 'incomplete_reason': 'max_output_tokens'}
    assert calls[0]['input_tokens'] == 7 and 'input_tokens' not in calls[1] and 'envelope' not in calls[1]
    assert parses[0]['attempt_id'] == calls[0]['attempt_id'] and 'attempt_id' not in parses[1]


# --- review findings: evidence only after the business logic accepted it ----------------------------------
def _native(qa, *, journal=True, reply_text='Hai điểm đúng không?'):
    owner, call, scope_id = uuid4(), uuid4(), uuid4()
    qa.mint(call, scope_id, marker(call))

    class Graph:
        def discard_playback(self, call_id):
            pass

        def run(self, turn):
            return VoiceReply(reply_text, Presentation(3, {'purpose': 'ROUTE'}))

        def close(self, call_id):
            pass

    state = dict(audio_epoch=2, context_revision=3, consent_enabled=False, interrupt_requested=False, native_graph_qa=True)
    dialogue = NativeDialogue(Graph(), call, SimpleNamespace(session_id=scope_id), owner, lambda c, s: (state, owner))
    dialogue.store = SimpleNamespace(final=lambda *args: journal)
    return dialogue, call, scope_id


def test_a_final_the_journal_rejects_is_not_reported_as_evidence(qa):
    async def run():
        dialogue, call, scope_id = _native(qa, journal=False)
        with pytest.raises(GsmError):
            await dialogue.turn(SimpleNamespace(generation=1, transcript='bị từ chối', audio_epoch=2))

    asyncio.run(run())
    events = {r['event'] for r in read(qa)}
    assert 'stt.final' not in events and 'turn.link' not in events and 'reply.sent' not in events


def test_a_rejected_playout_is_not_reported_as_accepted_and_reply_carries_the_join_keys(qa):
    async def run():
        dialogue, call, scope_id = _native(qa)
        reply = await dialogue.turn(SimpleNamespace(generation=4, transcript='đi Hồ Gươm', audio_epoch=2))
        too_early = SimpleNamespace(response_id=UUID(reply['response_id']), interrupted=False, playback_seconds=30)
        with pytest.raises(GsmError):
            await dialogue.playout(too_early)                # shorter than the playback it claims
        return scope_id

    scope_id = asyncio.run(run())
    rows = read(qa)
    ack = next(r['payload'] for r in rows if r['event'] == 'playback.ack' and r['payload']['path'] == 'playout')
    assert ack['accepted'] is False
    sent = next(r['payload'] for r in rows if r['event'] == 'reply.sent')
    assert sent['rtc_session_id'] == str(scope_id) and sent['generation'] == 4


def test_native_dialogue_close_still_cleans_up_when_revoking_fails(qa, monkeypatch):
    async def run():
        dialogue, call, scope_id = _native(qa)
        closed = []
        dialogue.graph.close = lambda call_id: closed.append(call_id)
        monkeypatch.setattr(qa, 'revoke', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('boom')))
        await dialogue.close()
        return closed, call

    closed, call = asyncio.run(run())
    assert closed == [call]


# --- review findings: worker isolation -------------------------------------------------------------------
def test_worker_text_permission_is_per_session_and_expires(tmp_path, monkeypatch):
    telemetry, chan = worker_with_channel(tmp_path)
    monkeypatch.setenv('GSM_LIVEKIT_SEMANTIC_CONTENT', '1')
    a = SimpleNamespace(call_session_id=uuid4(), session_id=uuid4())
    b = SimpleNamespace(call_session_id=uuid4(), session_id=uuid4())
    telemetry.grant_until[str(a.session_id)] = time.monotonic() + 30
    telemetry.emit(a, 'final', {'generation': 1, 'text': 'phiên A'})
    telemetry.emit(b, 'final', {'generation': 1, 'text': 'phiên B chưa được cấp quyền'})
    telemetry.grant_until[str(a.session_id)] = time.monotonic() - 1
    telemetry.emit(a, 'final', {'generation': 2, 'text': 'A sau khi hết hạn'})
    rows = read(chan)
    assert ['text' in r['payload'] for r in rows] == [True]
    chan.close()


def test_worker_telemetry_needs_the_workers_own_isolated_qa_switch(monkeypatch, tmp_path):
    worker_telemetry.reset_for_tests()
    for name in ('operational', 'diagnostic'):
        (tmp_path / f'{name}.jsonl').touch()
    monkeypatch.setenv('GSM_LIVEKIT_OTEL', '1')
    monkeypatch.setenv('GSM_OBS_OTLP_ENDPOINT', 'http://127.0.0.1:4318/v1/traces')
    monkeypatch.setenv('GSM_OBS_SPOOL_DIRECTORY', str(tmp_path))
    monkeypatch.setenv('GSM_RELEASE_SHA', 'a' * 40)
    monkeypatch.delenv('GSM_LIVEKIT_WORKER_QA', raising=False)
    assert worker_telemetry.get() is None and not (tmp_path / 'worker-semantic.jsonl').exists()
    worker_telemetry.reset_for_tests()
    monkeypatch.setenv('GSM_LIVEKIT_WORKER_QA', 'isolated-voice')
    try:
        assert worker_telemetry.get() is not None and (tmp_path / 'worker-semantic.jsonl').exists()
    finally:
        worker_telemetry.reset_for_tests()


def test_worker_grant_endpoint_does_not_exist_when_qa_debug_is_off(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.gsm import livekit_api

    semantic.shutdown()
    monkeypatch.setattr(livekit_api, 'authorize_worker', lambda request: None)
    app = FastAPI()
    app.include_router(livekit_api.router)
    response = TestClient(app).get(f'/internal/voice/livekit/{uuid4()}/semantic-grant', params={'session_id': str(uuid4())})
    assert response.status_code == 404


def test_diagnostics_are_throttled_before_any_database_work(qa, monkeypatch):
    api = _Api(monkeypatch)
    call, session = uuid4(), uuid4()
    api.api._DIAG_TOTAL.limit = 0
    try:
        assert api.post(call, session, [EVENT]).status_code == 429
    finally:
        api.api._DIAG_TOTAL.limit = 200
    assert api.queries == []                                    # the pool was never touched


def test_undeclared_oversized_diagnostics_are_cut_off_while_reading(qa, monkeypatch):
    api = _Api(monkeypatch)

    def body():
        for _ in range(100):
            yield b'x' * 1024                                  # chunked: no Content-Length to trust

    response = api.client.post(f'/calls/{uuid4()}/livekit/client-diagnostics', content=body())
    assert response.status_code == 413 and api.queries == []


def test_diagnostics_only_borrow_a_trace_for_a_response_the_dialogue_knows(qa, monkeypatch):
    call, session, response = uuid4(), uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    dialogue = SimpleNamespace(last_response_id=response, pending=None, _trace=None)
    api = _Api(monkeypatch, native={call: dialogue})
    assert api.post(call, session, [EVENT], response_id=str(response)).status_code == 204
    assert api.post(call, session, [EVENT], response_id=str(uuid4())).status_code == 204     # an unknown response
    rows = [r for r in read(qa) if r['event'] == 'client.diag']
    assert [r.get('response_id') for r in rows] == [str(response), None]


# --- second review round ----------------------------------------------------------------------------------
def test_basic_and_digest_credentials_are_removed_even_when_nested_in_json_strings(granted):
    import base64

    qa, _, _ = granted
    basic = base64.b64encode(b'synthetic-user:synthetic-pass').decode()
    text = f'Authorization: Basic {basic} and "headers": "Authorization: Digest username=abc, response=0123456789abcdef"'
    semantic.emit('tool.call', name='x', arguments={'n': 1}, result={'echo': json.dumps({'raw': text})})
    semantic.emit('stt.final', transcript=text, generation=1)
    blob = json.dumps(read(qa), ensure_ascii=False)
    assert basic not in blob and 'synthetic-pass' not in blob and '0123456789abcdef' not in blob


def test_a_revocation_that_lands_while_a_record_is_being_built_drops_the_record(qa, monkeypatch):
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    token = semantic.set_grant(qa.lookup(call, session))
    real = semantic._envelope

    def revoke_midway(*args, **kwargs):
        qa.revoke(call)                       # another task ends the session while this thread builds the record
        return real(*args, **kwargs)

    monkeypatch.setattr(semantic, '_envelope', revoke_midway)
    try:
        assert semantic.emit('stt.final', transcript='in flight', generation=1) is False
    finally:
        semantic.reset_grant(token)
    assert read(qa) == []


def test_a_released_session_cannot_be_granted_again_by_a_late_hook(qa):
    call, session = uuid4(), uuid4()
    qa.revoke(call, session)                  # the release won the race
    assert qa.mint(call, session, marker(call)) is False
    assert qa.mint(call, uuid4(), marker(call)) is True       # a different, newer session is fine


def test_worker_permission_dates_from_when_the_api_was_asked_not_when_it_answered(monkeypatch):
    clock = {'now': 100.0}

    class Client:
        def get(self, url, **kwargs):
            class Response:
                status = 200

                async def json(self):
                    return {'content': True}

                async def __aenter__(self):
                    clock['now'] += 3             # the answer took almost the whole timeout
                    return self

                async def __aexit__(self, *args):
                    return False

            return Response()

    monkeypatch.setattr(worker_telemetry.time, 'monotonic', lambda: clock['now'])
    telemetry = SimpleNamespace(grant_until={})
    session = uuid4()

    async def run():
        original = asyncio.sleep
        seen = {}

        async def stop(_seconds):
            seen.update(telemetry.grant_until)
            raise asyncio.CancelledError

        worker_telemetry.asyncio.sleep = stop
        try:
            with pytest.raises(asyncio.CancelledError):
                await worker_telemetry.WorkerTelemetry.grant_loop(
                    telemetry, Client(), 'http://127.0.0.1:8000', 'tok', uuid4(), session)
        finally:
            worker_telemetry.asyncio.sleep = original
        return seen

    seen = asyncio.run(run())
    assert seen[str(session)] == 100.0 + worker_telemetry._CACHE_SECONDS      # asked at 100, answered at 103


def test_reconstruction_does_not_mistake_repeated_parts_for_a_full_set():
    from scripts.qa_reconstruct_session import _joined

    def part(n, of, text, **extra):
        return {'payload': {'part': n, 'parts': of, 'raw': text}, **extra}

    assert _joined([part(1, 3, 'a'), part(2, 3, 'b'), part(3, 3, 'c')]) == ('abc', 'complete')
    assert _joined([part(1, 3, 'a'), part(1, 3, 'a'), part(3, 3, 'c')])[1] == 'parts_missing'
    assert _joined([part(1, 2, 'a'), part(2, 2, 'b', cut=True)])[1] == 'truncated'
    assert _joined([part(1, 3, 'a'), part(3, 3, 'c', cut=True)])[1] == 'truncated+parts_missing'


def test_structured_llm_input_keeps_the_projection_truncation_flag(granted):
    qa, _, _ = granted
    semantic.emit_parts('llm.message', 'content', {'rows': list(range(500))}, attempt_id='s', index=0, role='user')
    rows = read(qa)
    assert rows[-1]['cut'] is True and rows[-1]['truncated']


def test_playout_for_a_response_nobody_is_waiting_for_is_not_reported_as_accepted(qa):
    async def run():
        dialogue, call, scope_id = _native(qa)
        await dialogue.turn(SimpleNamespace(generation=1, transcript='đi Hồ Gươm', audio_epoch=2))
        await dialogue.playout(SimpleNamespace(response_id=uuid4(), interrupted=False, playback_seconds=0))

    asyncio.run(run())
    ack = next(r['payload'] for r in read(qa) if r['event'] == 'playback.ack' and r['payload']['path'] == 'playout')
    assert ack['accepted'] is False and ack['reason'] == 'ignored_not_pending'


def test_node_snapshots_preserve_in_place_edits_and_returned_output(granted):
    import dataclasses as dc

    qa, call, _ = granted

    @dc.dataclass
    class Memory:
        intent: str = ''

    def second_fn(state):
        state['call'].intent = 'BOOK'             # mutable dataclass
        state['snapshot']['revision'] = 2          # plain dict edited in place
        return {'decision': {'action': 'CONTINUE'}}

    memory = Memory()
    first = observability.observe_node('read_call', lambda s: {'snapshot': {'revision': 1}})
    second = observability.observe_node('interpret', second_fn)
    third = observability.observe_node('booking', lambda s: {})
    state = {'turn': SimpleNamespace(transcript='x'), 'call': memory}
    state.update(first(state))
    state.update(second(state))
    third(state)
    rows = read(qa)
    inputs = [r['payload']['input'] for r in rows if r['event'] == 'graph.node.input']
    assert len(inputs) == 3
    assert inputs[2]['call'] == {'intent': 'BOOK'} and inputs[2]['snapshot'] == {'revision': 2}
    result = next(r['payload'] for r in rows if r['event'] == 'graph.node' and r['payload']['node'] == 'interpret')
    assert result['after']['snapshot']['revision'] == 2
    assert result['diff']['snapshot'] == {'before': {'revision': 1}, 'after': {'revision': 2}}


# --- third review round ----------------------------------------------------------------------------------
def test_revoking_exactly_between_the_last_check_and_the_enqueue_cannot_leak_a_record(qa, monkeypatch):
    call, session = uuid4(), uuid4()
    qa.mint(call, session, marker(call))
    token = semantic.set_grant(qa.lookup(call, session))
    from threading import Event, Thread

    reached, release = Event(), Event()
    real = qa.sink.write_deferred

    def slow_enqueue(record):
        reached.set()
        release.wait(2)                      # a revoker thread now tries to end the grant
        return real(record)

    monkeypatch.setattr(qa.sink, 'write_deferred', slow_enqueue)
    results = []
    context = __import__('contextvars').copy_context()          # a plain Thread starts with an empty context
    emitter = Thread(target=lambda: context.run(lambda: results.append(semantic.emit('stt.final', transcript='racing', generation=1))))
    emitter.start()
    assert reached.wait(2)
    revoked = Event()

    def revoke():
        qa.revoke(call)                      # needs the same lock as the enqueue: it can only run after it
        revoked.set()

    revoker = Thread(target=revoke)
    revoker.start()
    assert not revoked.wait(.2)              # blocked until the in-flight enqueue is finished: no gap in between
    release.set()
    emitter.join(3)
    revoker.join(3)
    semantic.reset_grant(token)
    assert revoked.is_set() and results == [True]          # that record was accepted BEFORE the revoke took effect
    assert semantic.emit('stt.final', transcript='after', generation=2) is False
    assert [r['payload']['transcript'] for r in read(qa)] == ['racing']


def test_a_stale_join_hook_cannot_regrant_a_session_the_database_no_longer_owns(qa, monkeypatch):
    live = {'owner': True}
    livekit_api = _live_owner(monkeypatch, live)
    call, stale = uuid4(), uuid4()
    original = qa.mint_grant

    def mint_then_lose_ownership(*args, **kwargs):
        granted_ = original(*args, **kwargs)
        live['owner'] = False                # a newer join committed between the first check and the mint
        return granted_

    monkeypatch.setattr(qa, 'mint_grant', mint_then_lose_ownership)
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=stale, previous_session_id=None),
                                  SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert qa.lookup(call, stale) is None


def test_retrying_the_same_join_does_not_lose_its_own_grant(qa, monkeypatch):
    livekit_api = _live_owner(monkeypatch, {'owner': True})
    call, session = uuid4(), uuid4()
    body = SimpleNamespace(request_id=session, previous_session_id=None)
    for _ in range(3):
        livekit_api._grant_qa_session(call, body, SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
        assert qa.lookup(call, session) is not None


def test_more_credential_shapes_are_removed(granted):
    qa, _, _ = granted
    shapes = ['Authorization: Digest username="abc", response="0123456789abcdef"',
              json.dumps({'h': 'Authorization: Digest username="abc", response="0123456789abcdef"'}),
              'password: "my secret pass phrase" tiếp', 'Cookie: sid=cookiecanary; theme=dark; tok=cookiecanary2',
              'set-cookie: a=cookiecanary3', 'Bearer ab1']
    for index, text in enumerate(shapes):
        semantic.emit('stt.final', transcript=text, generation=index)
    blob = json.dumps(read(qa), ensure_ascii=False)
    for secret in ('0123456789abcdef', 'my secret pass phrase', 'cookiecanary', 'cookiecanary2', 'cookiecanary3', 'Bearer ab1'):
        assert secret not in blob, secret


def test_a_writer_flush_is_a_real_completion_signal(qa):
    call = uuid4()
    qa.mint(call, call, marker(call))
    token = semantic.set_grant(qa.lookup(call, call))
    try:
        for index in range(200):
            semantic.emit('stt.final', transcript=f'dòng {index}', generation=index)
    finally:
        semantic.reset_grant(token)
    assert qa.sink.flush(5) is True
    assert len(qa.sink.path.read_text(encoding='utf-8').splitlines()) == 200      # nothing still in flight


def test_attempted_counts_every_record_that_reached_the_writer_gate(granted):
    qa, _, _ = granted
    for index in range(5):
        semantic.emit('stt.final', transcript='x', generation=index)
    qa.sink.flush(5)
    stats = qa.stats()
    assert stats['attempted'] == stats['emitted'] == 5 and stats['dropped_error'] == 0


# --- fourth review round -----------------------------------------------------------------------------------
def _usable(chan, call, session):
    """Whether a record written under this session's grant would be accepted right now."""
    grant = chan.lookup(call, session)
    if grant is None:
        return False
    token = semantic.set_grant(grant)
    try:
        return semantic.emit('stt.final', transcript='probe', generation=0)
    finally:
        semantic.reset_grant(token)


def test_a_grant_is_not_usable_until_the_second_owner_check_passes(qa, monkeypatch):
    live = {'owner': True, 'calls': 0, 'seen_usable': []}
    livekit_api = _live_owner(monkeypatch, live)
    call, session = uuid4(), uuid4()
    real_row = livekit_api.row

    def second_check_sees_the_grant_unusable(*args):
        live['calls'] += 1
        if live['calls'] == 2:                              # the confirmation read: the grant exists but must be dormant
            live['seen_usable'].append(_usable(qa, call, session))
        return real_row(*args)

    monkeypatch.setattr(livekit_api, 'row', second_check_sees_the_grant_unusable)
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=session, previous_session_id=None),
                                  SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert live['seen_usable'] == [False]
    assert _usable(qa, call, session) is True               # activated once confirmed


def test_a_database_error_during_confirmation_leaves_no_usable_grant(qa, monkeypatch):
    live = {'owner': True}
    livekit_api = _live_owner(monkeypatch, live)
    calls = {'n': 0}
    real_row = livekit_api.row

    def second_read_fails(*args):
        calls['n'] += 1
        if calls['n'] == 2:
            raise OSError('database went away')
        return real_row(*args)

    monkeypatch.setattr(livekit_api, 'row', second_read_fails)
    call, session = uuid4(), uuid4()
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=session, previous_session_id=None),
                                  SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert qa.lookup(call, session) is None and _usable(qa, call, session) is False
    with observability.authenticated_call(call, '', session):
        assert not semantic.granted()


def test_a_late_hook_of_a_superseded_join_cannot_remove_the_newer_owners_grant(qa, monkeypatch):
    live = {'owner': True}
    livekit_api = _live_owner(monkeypatch, live)
    call, newer, stale = uuid4(), uuid4(), uuid4()
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=newer, previous_session_id=None),
                                  SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert _usable(qa, call, newer)
    live['owner'] = False                                   # the database says `stale` is not the owner any more
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=stale, previous_session_id=None),
                                  SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)}))
    assert _usable(qa, call, newer) is True and qa.lookup(call, stale) is None


def test_closing_the_spool_never_strands_or_silently_accepts_a_record(tmp_path):
    from threading import Event, Thread

    spool = Spool(tmp_path, channel='semantic', max_record_bytes=65536, ensure_ascii=False, create=True)
    gate, passed = Event(), Event()
    real = spool._enqueue

    def producer():
        spool.closing.is_set()                               # the producer has already passed the closing check
        passed.set()
        gate.wait(2)
        results.append(real({'late': 'record'}))

    results = []
    Thread(target=producer).start()
    assert passed.wait(2)
    spool.write_deferred({'early': 'record'})
    spool.close()                                            # writer drains records before exiting
    gate.set()
    time.sleep(.2)
    text = (tmp_path / 'semantic.jsonl').read_text(encoding='utf-8')
    assert 'early' in text                                   # enqueued before close: written
    assert results == [False] and 'late' not in text        # enqueued after close: refused, never reported accepted
    assert spool.flush(1) is True and spool.dropped >= 1


def test_a_batch_never_writes_past_the_file_cap(tmp_path):
    spool = Spool(tmp_path, channel='semantic', max_bytes=300, max_record_bytes=300, ensure_ascii=False, create=True)
    for index in range(40):
        spool.write_deferred({'n': index, 'pad': 'x' * 60})
    assert spool.flush(5)
    spool.close()
    assert (tmp_path / 'semantic.jsonl').stat().st_size <= 300


# --- fifth review round ------------------------------------------------------------------------------------
def test_hooks_running_in_any_order_never_remove_the_newest_owners_grant(qa, monkeypatch):
    live = {'owner': True, 'generation': 3}
    livekit_api = _live_owner(monkeypatch, live)
    call, a, c = uuid4(), uuid4(), uuid4()
    header = SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)})
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=c, previous_session_id=None), header)   # newest, gen 3
    assert _usable(qa, call, c)
    live['generation'] = 1                      # the late hook of the oldest join (A) now runs and still reads itself as owner
    livekit_api._grant_qa_session(call, SimpleNamespace(request_id=a, previous_session_id=None), header)
    assert _usable(qa, call, c) is True and qa.lookup(call, a) is None      # C untouched; A got nothing


def test_activation_applies_only_to_the_object_that_was_minted(qa):
    call, session = uuid4(), uuid4()
    first = qa.mint_grant(call, session, marker(call), pending=True)
    second = qa.mint_grant(call, session, marker(call), pending=True)       # a retry replaced it meanwhile
    assert first.revoked and qa.activate_grant(first) is False and second.active is False
    assert qa.activate_grant(second) is True and _usable(qa, call, session)
    qa.revoke_grant(second)
    assert qa.mint_grant(call, session, marker(call)) is not None           # no tombstone: a recovered retry can mint


def test_a_failed_confirmation_does_not_block_a_later_retry_of_the_same_join(qa, monkeypatch):
    live = {'owner': True}
    livekit_api = _live_owner(monkeypatch, live)
    calls = {'n': 0}
    real_row = livekit_api.row

    def second_read_fails_once(*args):
        calls['n'] += 1
        if calls['n'] == 2:
            raise OSError('transient')
        return real_row(*args)

    monkeypatch.setattr(livekit_api, 'row', second_read_fails_once)
    call, session = uuid4(), uuid4()
    body = SimpleNamespace(request_id=session, previous_session_id=None)
    header = SimpleNamespace(headers={'x-gsm-synthetic-marker': marker(call)})
    livekit_api._grant_qa_session(call, body, header)
    assert qa.lookup(call, session) is None
    livekit_api._grant_qa_session(call, body, header)                       # the database is back: the retry gets its grant
    assert _usable(qa, call, session) is True


def test_a_producer_racing_close_is_either_written_or_refused(tmp_path):
    from threading import Thread

    for _ in range(20):
        spool = Spool(tmp_path, channel='semantic', max_record_bytes=65536, ensure_ascii=False, create=True)
        results = []
        workers = [Thread(target=lambda i=i: results.append(spool.write_deferred({'n': i}))) for i in range(40)]
        for worker in workers:
            worker.start()
        spool.close()
        for worker in workers:
            worker.join()
        written = len((tmp_path / 'semantic.jsonl').read_text(encoding='utf-8').splitlines()) if (tmp_path / 'semantic.jsonl').exists() else 0
        assert sum(results) == written, (sum(results), written)             # "accepted" always means "on disk"
        (tmp_path / 'semantic.jsonl').unlink()

def test_expired_spool_is_cleared_on_idle_startup(tmp_path):
    path = tmp_path / 'semantic.jsonl'
    path.write_text(json.dumps({'time_ms': int(time.time() - 3600) * 1000, 'text': 'old fixture'}) + '\n',
                    encoding='utf-8')
    spool = Spool(tmp_path, channel='semantic', create=True, retention_seconds=60)
    try:
        deadline = time.monotonic() + 2
        while path.stat().st_size and time.monotonic() < deadline:
            time.sleep(.01)
        assert path.stat().st_size == 0
    finally:
        spool.close()


def test_reconstruction_resolves_rtc_session_and_joins_interruption(qa, tmp_path, monkeypatch):
    from scripts.qa_reconstruct_session import reconstruct

    telemetry, worker_channel = worker_with_channel(tmp_path)
    owner, call, session = uuid4(), uuid4(), uuid4()
    scope = SimpleNamespace(call_session_id=call, session_id=session)
    qa.mint(call, session, marker(call))
    telemetry.grant_until[str(session)] = time.monotonic() + 30
    monkeypatch.setenv('GSM_LIVEKIT_SEMANTIC_CONTENT', '1')
    from opentelemetry.sdk.trace import TracerProvider

    tracer = TracerProvider().get_tracer('native-fixture')
    monkeypatch.setattr(observability, '_runtime', observability.Telemetry(tracer, lambda _: None, RELEASE, KEY, 'qa'))
    client, _ = _deepseek_client(tmp_path, monkeypatch, ['{"action":"CONTINUE"}'])

    class Graph:
        def discard_playback(self, _call):
            pass

        def run(self, turn):
            def interpret(state):
                client.complete({'response_format': {'json_schema': {'name': 'gsm_voice_turn', 'schema': {}}},
                                 'messages': [{'role': 'user', 'content': state['utterance']}]})
                semantic.parse_result('interpret', ok=True, parsed={'action': 'CONTINUE'})
                semantic.emit('tool.call', name='read_call', arguments={'request': 'fixture'},
                              result={'status': 'ACTIVE'})
                return {'action': 'CONTINUE'}

            observability.observe_node('interpret', interpret)({'utterance': turn.transcript})
            return VoiceReply('Hai điểm đúng không?', Presentation(3, {'purpose': 'ROUTE'}))

        def close(self, _call):
            pass

    async def run():
        state = dict(audio_epoch=2, context_revision=3, consent_enabled=False,
                     interrupt_requested=False, native_graph_qa=True)
        dialogue = NativeDialogue(Graph(), call, scope, owner, lambda *_: (state, owner))
        dialogue.store = SimpleNamespace(final=lambda *args: True)
        telemetry.emit(scope, 'vad_start', {'generation': 1, 'audio_epoch': 2})
        telemetry.emit(scope, 'interim', {'generation': 1, 'text': 'Tôi muốn đi'})
        telemetry.emit(scope, 'final', {'generation': 1, 'text': 'Tôi muốn đi Hồ Gươm'})
        message = SimpleNamespace(generation=1, transcript='Tôi muốn đi Hồ Gươm', audio_epoch=2)
        result = await dialogue.turn(message)
        response = UUID(result['response_id'])
        await dialogue.playout(SimpleNamespace(response_id=response, interrupted=True, playback_seconds=.3))
        telemetry.emit(scope, 'tts_cancelled', {'response_id': str(response), 'generation': 1, 'interrupted': True})
        with pytest.raises(GsmError):
            await dialogue.turn(message)
        await dialogue.close()

    asyncio.run(run())
    try:
        rows = read(qa) + read(worker_channel)
        report = reconstruct(reversed(rows), session_id=str(session))
        assert report['call_id'] == str(call)
        turn, = report['turns']
        assert turn['trace_id'] and len(turn['trace_id']) == 32
        assert turn['customer_said'] == ['Tôi muốn đi Hồ Gươm']
        assert turn['llm'][0]['raw_response'] == '{"action":"CONTINUE"}'
        assert turn['llm'][0]['parse'][0]['parsed'] == {'action': 'CONTINUE'}
        assert turn['nodes'][0]['state_diff']
        assert turn['tool_calls'][0]['result'] == {'status': 'ACTIVE'}
        assert turn['agent_said'][0] == 'Hai điểm đúng không?'
        assert turn['playback'][0]['interrupted'] is True
        assert {'vad_start', 'interim', 'final', 'tts_cancelled'} <= {r['event'] for r in turn['timeline']}
        assert all(r['call_id'] == str(call) for r in rows)
        (tmp_path / 'reconstructed.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')
        assert all([r['seq'] for r in rows if r['producer'] == side] ==
                   sorted(r['seq'] for r in rows if r['producer'] == side) for side in ('api', 'worker'))
    finally:
        worker_channel.close()


def test_vietmap_semantic_selection_keeps_order_and_excludes_raw_reference(granted, monkeypatch):
    from src.gsm import vietmap

    qa, _, _ = granted
    provider_ref = 'fixture-provider-private-reference'
    rows = [{'name': 'Hồ Gươm', 'display': 'Hồ Gươm', 'ref_id': provider_ref}, {'display': 'X'}]
    monkeypatch.setattr(vietmap, '_domestic_record', lambda _: True)
    monkeypatch.setattr(vietmap, '_numbered_match', lambda *_: True)
    monkeypatch.setattr(vietmap, '_matches_locality', lambda *_: True)
    monkeypatch.setattr(vietmap, '_query_tail_present', lambda *_: True)
    monkeypatch.setattr(vietmap, '_get', lambda *a, **k: rows)
    vietmap._semantic_result('autocomplete', rows, False)
    result = vietmap.suggest('Hồ Gươm')
    assert result[0]['ref'] == provider_ref
    evidence = read(qa)
    assert provider_ref not in json.dumps(evidence)
    assert [r['payload']['outcome'] for r in evidence if r['event'] == 'vietmap.candidate'] == [
        'returned', 'returned', 'ranked', 'rejected',
    ]
    assert evidence[-1]['payload']['outcome'] == 'shortlisted'


def test_old_native_dialogue_close_preserves_newer_session_grant(qa):
    async def run():
        dialogue, call, old_session = _native(qa)
        successor = uuid4()
        assert qa.mint(call, successor, marker(call), generation=2)
        await dialogue.close()
        assert qa.lookup(call, old_session) is None
        assert qa.lookup(call, successor) is not None
        assert qa.mint(call, successor, marker(call), generation=2)

    asyncio.run(run())


def test_reconstruction_preserves_producer_order_when_clock_moves_backwards():
    from scripts.qa_reconstruct_session import _ordered

    records = [
        {'producer_instance': 'api', 'seq': 1, 'time_ms': 100},
        {'producer_instance': 'worker', 'seq': 1, 'time_ms': 80},
        {'producer_instance': 'api', 'seq': 2, 'time_ms': 70},
    ]
    assert _ordered(reversed(records)) == [records[1], records[0], records[2]]
