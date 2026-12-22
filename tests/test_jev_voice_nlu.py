import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
import requests

from src.agents import voice_address_judge as judge
from src.agents.voice_turn_semantics import BOOKING_VERIFICATION_UNAVAILABLE, SCHEMA
from src.config import Settings
from src.gsm.auth import GsmError
from src.services.voice_booking.host import configured_host
from src.services.voice_booking.support import NLU_CALL_REF

MAP = {
    'utterance': 'Tới ga, số của tôi là 0901234567', 'service_region': 'VIETNAM',
    'endpoints': {'pickup': {'query': None, 'candidates': []}, 'dropoff': {
        'query': 'ga', 'candidates': [{'id': 'dropoff-1', 'name': 'Ga', 'label': 'Ga'}],
    }},
}
OFFER = {'booking_for': 'SELF', 'presented_question': 'Bạn đồng ý đặt xe chứ?',
         'presented_offer': 'Xe Eco, 90.000 đồng'}


@pytest.fixture
def runtime(monkeypatch, tmp_path):
    for key, value in {'GSM_VOICE_USAGE_DIR': str(tmp_path), 'DEEPSEEK_API_KEY': 'ds-test',
                       'TYPESAFE_API_KEY': 'jev-test', 'GSM_NLU_REQUESTS_PER_DAY': '20'}.items():
        monkeypatch.setenv(key, value)
    calls, closed, replies, hosts = [], [], [], []

    def post(session, url, **kwargs):
        calls.append((session, url, kwargs))
        status, body = replies.pop(0)
        if isinstance(body, Exception):
            raise body
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(body).encode()
        return response

    monkeypatch.setattr(requests.Session, 'post', post)
    monkeypatch.setattr(requests.Session, 'close', lambda session: closed.append(session))

    def build(map_provider=None, consent_provider=None):
        settings = {}
        if map_provider:
            settings['gsm_nlu_map_judge_provider'] = map_provider
        if consent_provider:
            settings['gsm_nlu_consent_provider'] = consent_provider
        host = configured_host(Settings(_env_file=None, app_env='test', **settings))
        hosts.append(host)
        return host

    yield build, calls, replies, closed, tmp_path / 'deepseek-nlu-usage.jsonl'
    for host in hosts:
        host.close()


def deepseek(value):
    return 200, {'status': 'completed', 'output': [{'type': 'message', 'role': 'assistant', 'content': [
        {'type': 'output_text', 'text': json.dumps(value)},
    ]}]}


def jev(**choices):
    return 200, {'answers': {key: {'type': 'choice', 'choice': value} for key, value in choices.items()}}


@pytest.fixture
def frozen_map(monkeypatch):
    # Keep the production factory and adapter, supply a frozen candidate state at the lookup seam.
    def lookup(client, *_args):
        return judge._judge(client, MAP)

    monkeypatch.setattr(judge, 'checked_lookup', lookup)


@pytest.mark.parametrize(('map_provider', 'consent_provider'), [
    (None, None), ('DEEPSEEK', 'JEV'), ('JEV', 'DEEPSEEK'), ('JEV', 'JEV'),
])
def test_configured_providers_mask_pii_and_share_ledger(runtime, frozen_map, map_provider, consent_provider):
    build, calls, replies, _, ledger = runtime
    host = build(map_provider, consent_provider)
    replies.extend([
        jev(dropoff='ASSESS', **{'dropoff-1': 'MATCH'}) if map_provider == 'JEV' else
        deepseek({'dropoff': {'status': 'ASSESS', 'matches': {'dropoff-1': 'MATCH'}}}),
        jev(decision='DENY') if consent_provider == 'JEV' else deepseek({'decision': 'DENY'}),
    ])
    assert host.graph._address_lookup('', 'dropoff', '')['dropoff'] == {'action': 'PROPOSE', 'ids': ['dropoff-1']}
    assert host.graph._verify_booking_consent('Số của tôi là 0901234567, chưa đặt', OFFER) == 'DENY'
    for (_, url, request), expected in zip(calls, (map_provider, consent_provider), strict=True):
        assert url == ('https://api.typesafe.ai/v1/systemone' if expected == 'JEV' else
                       'https://api.deepseek.com/responses')
        assert request['timeout'] == (5, 15) and request['allow_redirects'] is False
        assert '0901234567' not in json.dumps(request['json'])
        if expected == 'JEV':
            assert request['json']['model'] == 'jev-1.14.0'
    if consent_provider == 'JEV':
        questions = calls[1][2]['json']['questions']
        assert set(questions) == {'decision'}
        question = questions['decision']
        assert question['type'] == 'choice'
        assert set(question['criteria']) == {'AUTHORIZE', 'DENY', 'UNCERTAIN'}
        assert 'Return only the schema object' not in question['instructions']
    if map_provider == consent_provider == 'JEV':
        assert calls[0][0] is calls[1][0]
    assert len(ledger.read_text().splitlines()) == 2


def test_exhausted_map_format_retry_surfaces_existing_error(runtime, monkeypatch):
    build, calls, replies, _, ledger = runtime
    endpoint = MAP['endpoints']['dropoff']
    monkeypatch.setattr(judge, '_autocomplete', lambda *_: (endpoint['candidates'], {'dropoff-1': None}))
    host = build('JEV')
    replies.extend([jev(dropoff='ASSESS'), (200, ['not an object'])])
    with pytest.raises(GsmError) as error:
        host.graph._address_lookup(MAP['utterance'], 'dropoff', endpoint['query'])
    assert error.value.data['code'] == 'ADDRESS_JUDGE_INVALID_FORMAT'
    assert len(calls) == len(ledger.read_text().splitlines()) == 2


def test_map_invalid_completed_response_retries_exactly_and_shares_cap(runtime, frozen_map, monkeypatch):
    build, calls, replies, _, ledger = runtime
    monkeypatch.setenv('GSM_NLU_REQUESTS_PER_DAY', '2')
    host = build('JEV', 'JEV')
    replies.extend([jev(dropoff='ASSESS'), jev(dropoff='UNCLEAR', **{'dropoff-1': 'OTHER'})])
    assert host.graph._address_lookup('', 'dropoff', '')['dropoff'] == {'action': 'ASK', 'ids': []}
    assert calls[0][2]['json'] == calls[1][2]['json']
    with pytest.raises(GsmError) as error:
        host.graph._verify_booking_consent('Có', OFFER)
    assert error.value.data['code'] == 'LLM_REQUEST_LIMIT'
    assert len(calls) == len(ledger.read_text().splitlines()) == 2


def test_deepseek_interpretation_exhausts_shared_per_call_cap(runtime, monkeypatch):
    build, calls, replies, _, ledger = runtime
    monkeypatch.setenv('GSM_NLU_REQUESTS_PER_CALL', '1')
    host = build('JEV', 'JEV')
    replies.append(deepseek(dict.fromkeys(SCHEMA['properties']) | {'utterance_evidence': 'đón tôi'}))

    token = NLU_CALL_REF.set('synthetic-call')
    try:
        assert host.graph._interpret('đón tôi', {})['evidence'] == 'đón tôi'
        with pytest.raises(GsmError) as error:
            host.graph._verify_booking_consent('Đặt giúp tôi', OFFER)
        assert error.value.data['code'] == 'LLM_REQUEST_LIMIT'
    finally:
        NLU_CALL_REF.reset(token)
    assert len(calls) == len(ledger.read_text().splitlines()) == 1
    assert calls[0][1] == 'https://api.deepseek.com/responses'
    assert 'max_output_tokens' not in calls[0][2]['json']


@pytest.mark.parametrize('failure', [(302, {}), (500, {}), (None, requests.Timeout())])
def test_map_does_not_retry_transport_failure(runtime, frozen_map, failure):
    build, calls, replies, _, ledger = runtime
    host = build('JEV')
    replies.append(failure)
    with pytest.raises((ValueError, requests.RequestException)):
        host.graph._address_lookup('', 'dropoff', '')
    assert len(calls) == len(ledger.read_text().splitlines()) == 1


@pytest.mark.parametrize('failure', [jev(decision='YES'), jev(decision='AUTHORIZE', extra='DENY'),
                                     (503, {}), (None, requests.Timeout())])
def test_consent_fails_closed_without_retry(runtime, failure):
    build, calls, replies, _, ledger = runtime
    host = build(consent_provider='JEV')
    replies.append(failure)
    with pytest.raises(GsmError) as error:
        host.graph._verify_booking_consent('Có', OFFER)
    assert error.value.data['code'] == BOOKING_VERIFICATION_UNAVAILABLE
    assert len(calls) == len(ledger.read_text().splitlines()) == 1


def test_parallel_workers_reuse_separate_sessions_and_close_on_shutdown(runtime, frozen_map):
    build, calls, replies, closed, _ = runtime
    host = build('JEV', 'JEV')
    replies.extend([jev(dropoff='ASSESS', **{'dropoff-1': 'MATCH'})] * 4)
    barrier = Barrier(2)

    def worker(_):
        barrier.wait(timeout=5)
        host.graph._parallel_address_lookup('', 'dropoff', '')
        host.graph._parallel_address_lookup('', 'dropoff', '')

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(worker, range(2)))
    sessions = [record[0] for record in calls]
    assert len(set(sessions)) == 2
    assert all(sessions.count(session) == 2 for session in set(sessions))
    host.close()
    assert all(closed.count(session) == 1 for session in set(sessions))
