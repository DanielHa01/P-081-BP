import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_OFF, ALWAYS_ON
from pydantic import SecretStr

from src.observability import runtime
from src.observability.events import Spool


@pytest.fixture
def installed(monkeypatch):
    def install(sampler=ALWAYS_ON):
        records = []
        exporter = InMemorySpanExporter()
        provider = TracerProvider(sampler=sampler)
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        tracer = provider.get_tracer('test')
        monkeypatch.setattr(runtime, '_runtime', runtime.Telemetry(tracer, records.append, 'a' * 40, b'qa-key'))
        return records, exporter

    return install


def test_llm_provider_trace_distinguishes_operations_and_keeps_only_safe_usage(installed, monkeypatch, tmp_path):
    import httpx
    import requests
    from opentelemetry.trace import StatusCode

    from src.gsm import provider_http, vietmap
    from src.services.voice_booking.deepseek import DeepSeekBookingClient
    from src.services.voice_booking.jev import JevClient

    records, exporter = installed()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "private-test-key")
    monkeypatch.setenv("TYPESAFE_API_KEY", "private-test-key")
    monkeypatch.setattr("src.services.voice_booking.jev.record_nlu_request", lambda _ledger: None)

    def post(_session, _url, **kwargs):
        if "pickup" in kwargs["json"].get("questions", {}):
            raise requests.Timeout("private-test-exception")
        response = requests.Response()
        response.status_code = 429 if "map_candidate_judgment" in str(kwargs["json"]) else 200
        response._content = json.dumps({
            "status": "completed",
            "output": [{"type": "message", "role": "assistant",
                        "content": [{"type": "output_text", "text": "private-test-output"}]}],
            "usage": {"input_tokens": 120, "output_tokens": 12, "private-test-usage": "private-test-output"},
        }).encode()
        return response

    monkeypatch.setattr(requests.Session, "post", post)
    deepseek = DeepSeekBookingClient(ledger=tmp_path / "ledger")
    jev = JevClient(ledger=tmp_path / "ledger")
    monkeypatch.setattr(provider_http, "send", lambda *_args, **_kwargs: httpx.Response(200, json={}))
    with runtime.voice_turn(uuid4(), uuid4(), 0):
        for operation in ("gsm_voice_turn", "map_candidate_judgment"):
            deepseek.complete({"messages": [{"content": "private-test-input"}],
                               "response_format": {"json_schema": {"name": operation, "schema": {}}}})
        jev.post({"model": "jev-1.14.0", "questions": {"decision": {}}})
        with pytest.raises(requests.Timeout):
            jev.post({"model": "jev-1.14.0", "questions": {"pickup": {}}})
        for endpoint in ("autocomplete", "place"):
            with runtime.provider_request("vietmap", endpoint) as observation:
                vietmap._request(endpoint, {}, "private-test-key", observation)
    deepseek.close()
    jev.close()

    spans = exporter.get_finished_spans()
    attempts = {(s.attributes["gsm.provider"], s.attributes["gsm.operation"]): s
                for s in spans if s.name == "voice.provider.request"}
    assert set(attempts) == {("deepseek", "interpret"), ("deepseek", "map_judge"), ("jev", "consent_verifier"),
                             ("jev", "map_judge"), ("vietmap", "autocomplete"), ("vietmap", "place")}
    for operation, provider, model in (
        ("interpret", "deepseek", "deepseek-flash"),
        ("consent_verifier", "jev", "jev-1.14.0"),
    ):
        attrs = attempts[provider, operation].attributes
        assert attrs["gsm.provider"] == provider and attrs["gsm.model"] == model
        assert attrs["gsm.input_tokens"] == 120 and attrs["gsm.output_tokens"] == 12
        assert attrs["http.response.status_code"] == 200 and attrs["gsm.rpc_ms"] >= 0
    assert attempts["deepseek", "map_judge"].attributes["http.response.status_code"] == 429
    assert attempts["deepseek", "map_judge"].attributes["gsm.error_kind"] == "http"
    assert attempts["deepseek", "map_judge"].status.status_code == StatusCode.ERROR
    assert attempts["jev", "map_judge"].attributes["gsm.error_kind"] == "timeout"
    for endpoint in ("autocomplete", "place"):
        attrs = attempts["vietmap", endpoint].attributes
        assert attrs["http.response.status_code"] == 200 and attrs["gsm.rpc_ms"] >= 0
        assert "gsm.model" not in attrs and "gsm.input_tokens" not in attrs
    assert {"jev.rpc", "jev.ledger"} <= {s.name for s in spans}
    assert any(item.get("stage") == "jev.http_status" for item in records)
    assert "private-test" not in (repr(records) + "".join(s.to_json() for s in spans))


def test_address_diagnostics_join_refs_without_exporting_identifiers(installed):
    records, exporter = installed()
    list_id = uuid4()
    candidate = "private-candidate"
    place = "private-place"
    with runtime.voice_turn(uuid4(), uuid4(), 0):
        runtime.map_judge_verdict("pickup", "PROPOSE", [place, "private-other"], [place])
        runtime.candidate_list_event("offered", "pickup", list_id=list_id,
                                     candidates=[candidate], places=[place])
        runtime.candidate_selection_input("pickup", list_id, {
            "operation": "SELECT", "number": 1, "menu_number": 1, "name": "private-name",
        })
        runtime.candidate_list_event("skipped", "pickup", list_id=list_id, reason="no_select")
        runtime.candidate_list_event("rejected", "pickup", list_id=list_id, reason="invalid_reference")
        runtime.candidate_list_event("accepted", "pickup", list_id=list_id,
                                     candidates=[candidate], ordinal=1)
        runtime.candidate_list_event("rejected", "pickup", reason="private-reason")

    events = {event.name: dict(event.attributes) for span in exporter.get_finished_spans() for event in span.events}
    verdict = events["graph.map_judge.verdict"]
    offered = events["graph.candidate_list.offered"]
    rejected = events["graph.candidate_list.rejected"]
    accepted = events["graph.candidate_list.accepted"]
    interpreted = events["graph.candidate_list.interpreted"]
    assert verdict["action"] == "PROPOSE"
    assert len(verdict["candidate_place_refs"]) == 2
    assert verdict["kept_place_refs"] == offered["place_refs"]
    assert offered["candidate_refs"] == accepted["candidate_refs"]
    assert offered["list_ref"] == rejected["list_ref"] == accepted["list_ref"] == interpreted["list_ref"]
    assert rejected["reason"] == "invalid_reference"
    assert events["graph.candidate_list.skipped"]["reason"] == "no_select"
    assert interpreted["operation"] == "SELECT"
    assert all(interpreted[field] is True for field in ("has_number", "has_name", "has_menu_number", "number_matches_menu"))
    assert "private-" not in repr((records, events))
    assert str(list_id) not in repr((records, events))
    exporter.clear()
    with runtime.voice_turn(uuid4(), uuid4(), 0):
        runtime.map_judge_verdict("pickup", "PROPOSE", [place], [place])
    new_verdict = exporter.get_finished_spans()[0].events[0]
    assert new_verdict.attributes["kept_place_refs"] != verdict["kept_place_refs"]


def test_candidate_list_trace_leaves_the_graph_choice_and_booking_state_unchanged(installed):
    from tests.test_api.test_voice_booking_graph import VoiceBookingGraphTests

    records, exporter = installed()
    graph_case = VoiceBookingGraphTests()
    graph_case.setUp()
    with runtime.voice_turn(graph_case.call, uuid4(), graph_case.backend.epoch):
        turn, reply, choices = graph_case.candidate_list_turn()
        graph_case.play(turn, reply)
        _, route = graph_case.send("Số một", action="UNCLEAR")
    assert route.presentation.binding["pickup_candidate_id"] == choices[0]["candidate_id"]
    assert not graph_case.backend.route_confirmed and not graph_case.backend.bookings
    events = {event.name: event.attributes for span in exporter.get_finished_spans() for event in span.events}
    offered = events["graph.candidate_list.offered"]
    accepted = events["graph.candidate_list.accepted"]
    assert accepted["list_ref"] == offered["list_ref"] and accepted["ordinal"] == 1
    assert accepted["candidate_refs"] == offered["candidate_refs"][:1]
    serialized = repr(records) + repr(events)
    assert not any(choice["candidate_id"] in serialized or choice["label"] in serialized for choice in choices)


def test_deepseek_transport_records_safe_headers_and_body_failure(installed, monkeypatch):
    import requests
    import urllib3

    from src.services.voice_booking.deepseek import DeepSeekBookingClient

    records, exporter = installed()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "private-key")
    cause = urllib3.exceptions.ReadTimeoutError(None, "/private-url", "private-message")
    failure = requests.ConnectionError(cause)
    observed = []
    session = requests.Session()
    session.hooks["response"].append(lambda response, **kwargs: observed.append(response.status_code))

    def post(_url, **kwargs):
        response = requests.Response()
        response.status_code = 200
        for hook in kwargs.get("hooks", session.hooks)["response"]:
            assert hook(response) is None
        raise failure

    monkeypatch.setattr(session, "post", post)
    client = DeepSeekBookingClient(session=session)
    with runtime.voice_turn(uuid4(), uuid4(), 0), pytest.raises(requests.ConnectionError) as exc:
        client.complete({"messages": [], "response_format": {"json_schema": {"name": "gsm_voice_turn", "schema": {}}}})
    client.close()
    assert exc.value is failure and observed == [200]
    span = next(item for item in exporter.get_finished_spans() if item.name == "voice.provider.request")
    assert span.attributes["gsm.error_kind"] == "transport"
    assert span.attributes["gsm.transport.exception"] == "ConnectionError"
    assert span.attributes["gsm.transport.cause"] == "ReadTimeoutError"
    assert span.attributes["gsm.transport.phase"] == "read_body"
    assert span.attributes["http.response.status_code"] == 200
    assert span.attributes["gsm.transport.headers_ms"] >= 0
    assert "private-" not in repr(records) + span.to_json()


@pytest.mark.asyncio
async def test_concurrent_turns_preserve_parent_and_independent_pseudonyms(installed):
    records, exporter = installed()
    first_call, second_call = uuid4(), uuid4()

    def interpret():
        with runtime.node('interpret'):
            runtime.graph_decision('booking', 'BOOK', 'address-secret')

    async def turn(call_id):
        with runtime.voice_turn(call_id, uuid4(), 2):
            await asyncio.to_thread(interpret)
            await asyncio.sleep(0)

    await asyncio.gather(turn(first_call), turn(second_call))
    roots = {item.context.span_id: item for item in exporter.get_finished_spans() if item.name == 'voice.turn'}
    children = [item for item in exporter.get_finished_spans() if item.name == 'graph.interpret']
    assert len(roots) == len(children) == 2
    for item in children:
        parent = roots[item.parent.span_id]
        assert item.context.trace_id == parent.context.trace_id
    decisions = [event for event in records if event['event'] == 'graph.decision']
    assert len({event['session_ref'] for event in decisions}) == 2
    assert all(event['edge'] == 'booking' and event['intent'] == 'BOOK' for event in decisions)
    serialized = json.dumps(records) + ''.join(item.to_json() for item in exporter.get_finished_spans())
    assert 'address-secret' not in serialized and str(first_call) not in serialized and str(second_call) not in serialized


def test_unsampled_decision_is_logged_and_exception_content_is_not_exported(installed):
    records, exporter = installed(ALWAYS_OFF)
    with runtime.voice_turn(uuid4(), uuid4(), 0):
        runtime.graph_decision('handoff', 'HANDOFF', None)
    decision = next(event for event in records if event['event'] == 'graph.decision')
    assert decision['edge'] == 'handoff' and not decision['trace_sampled']
    assert not exporter.get_finished_spans()

    records, exporter = installed()
    with pytest.raises(ValueError, match='secret-value'):
        with runtime.voice_turn(uuid4(), uuid4(), 0), runtime.phase('voice.stt'):
            raise ValueError('secret-value')
    assert records[-1]['outcome'] == 'error'
    assert all('secret-value' not in item.to_json() for item in exporter.get_finished_spans())


def test_disabled_and_unavailable_event_sink_preserve_behavior(installed, monkeypatch):
    monkeypatch.setattr(runtime, '_runtime', None)
    with runtime.voice_turn(uuid4(), uuid4(), 0), runtime.node('interpret'):
        runtime.graph_decision('booking', 'BOOK', None)

    _, exporter = installed()

    def broken_sink(event):
        raise RuntimeError('private error')

    monkeypatch.setattr(runtime._runtime, 'write', broken_sink)
    with runtime.voice_turn(uuid4(), uuid4(), 0), runtime.node('interpret'):
        runtime.graph_decision('booking', 'BOOK', None)
    assert len(exporter.get_finished_spans()) == 2


def test_spool_rolls_over_in_place_and_keeps_accepting_records(tmp_path):
    path = tmp_path / 'operational.jsonl'
    path.touch()
    inode = path.stat().st_ino
    spool = Spool(tmp_path, max_bytes=25)
    spool.write({'event': 'one'})
    spool.write({'event': 'two'})
    spool.close()
    assert path.read_text() == '{"event":"two"}\n'
    assert path.stat().st_ino == inode
    assert spool.dropped == 0
    assert spool.stats()["rotated_bytes"] == len('{"event":"one"}\n')


def test_health_reports_operational_pressure_on_an_independent_spool(tmp_path, monkeypatch):
    from queue import Full

    (tmp_path / 'operational.jsonl').touch()
    (tmp_path / 'diagnostic.jsonl').touch()
    spool = Spool(tmp_path)
    health = Spool(tmp_path, channel='diagnostic', max_bytes=1_024)

    def queue_full(_):
        raise Full

    monkeypatch.setattr(spool.records, "put_nowait", queue_full)
    spool.write({"event": "sample"})
    heartbeat = runtime._HealthReporter(spool, health, 'a' * 40, 'test')
    heartbeat.emit()
    heartbeat.emit()
    spool.close()
    health.close()
    records = [json.loads(line) for line in (tmp_path / 'diagnostic.jsonl').read_text().splitlines()]
    assert [(row["event"], row["records_dropped"]) for row in records] == [
        ("telemetry.health", 1), ("telemetry.health", 0),
    ]


def test_http_contract_keeps_request_id_and_traces_validation_without_input(installed):
    from src.main import app

    records, exporter = installed()
    with TestClient(app) as client:
        response = client.post('/api/v1/calls', json={'secret': 'private-sentinel'})
    assert response.status_code == 422
    assert response.headers['X-Request-ID'] == response.json()['meta']['trace_id']
    record = next(event for event in records if event['event'] == 'api.outcome')
    assert record['operation'] == 'createCall' and record['status'] == 422
    assert 'private-sentinel' not in json.dumps(records) + ''.join(s.to_json() for s in exporter.get_finished_spans())


@pytest.mark.parametrize('header_var', ['OTEL_EXPORTER_OTLP_TRACES_HEADERS', 'OTEL_EXPORTER_OTLP_HEADERS'])
def test_local_otlp_export_joins_spool_and_omits_ambient_headers(tmp_path, monkeypatch, caplog, header_var):
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

    requests = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers['Content-Length']))
            requests.append((dict(self.headers), ExportTraceServiceRequest.FromString(body)))
            self.send_response(200)
            self.end_headers()

    server = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    path = tmp_path / 'operational.jsonl'
    path.touch()
    diagnostic = tmp_path / 'diagnostic.jsonl'
    diagnostic.touch()
    monkeypatch.setenv('GSM_RELEASE_SHA', 'a' * 40)
    monkeypatch.delenv('OTEL_EXPORTER_OTLP_TRACES_HEADERS', raising=False)
    monkeypatch.delenv('OTEL_EXPORTER_OTLP_HEADERS', raising=False)
    monkeypatch.setenv(header_var, 'Authorization=private-sentinel,X-Fixture-Token=private-sentinel,malformed-secret-sentinel')
    settings = SimpleNamespace(gsm_obs_enabled=True, gsm_obs_sampling_rate=.1, gsm_obs_qa_full_sample=True, gsm_obs_environment='qa',
                               gsm_obs_otlp_endpoint=f'http://127.0.0.1:{server.server_port}/v1/traces',
                               app_env='test', gsm_jwt_secret=SecretStr('test-key'),
                               gsm_obs_spool_directory=str(tmp_path))
    try:
        with runtime.lifespan(settings):
            with runtime.voice_turn(uuid4(), uuid4(), 0), runtime.node('interpret'):
                runtime.graph_decision('booking', 'BOOK', 'private-sentinel')
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=1)
    headers, message = requests[0]
    spans = [span for resource in message.resource_spans for scope in resource.scope_spans for span in scope.spans]
    decision = next(item for line in path.read_text().splitlines() if (item := json.loads(line))['event'] == 'graph.decision')
    assert decision['trace_id'] in {span.trace_id.hex() for span in spans}
    assert {'voice.turn', 'graph.interpret'} <= {span.name for span in spans}
    assert not {'authorization', 'x-fixture-token'} & {name.lower() for name in headers}
    assert 'private-sentinel' not in str(headers) + str(message) + path.read_text() + diagnostic.read_text()
    assert 'malformed-secret-sentinel' not in caplog.text
    heartbeat, = [json.loads(line) for line in diagnostic.read_text().splitlines()]
    assert (heartbeat['event'], heartbeat['environment'], heartbeat['records_dropped']) == (
        'telemetry.health', 'qa', 0,
    )


@pytest.mark.asyncio
async def test_two_voice_turns_join_graph_and_playback_without_content(installed):
    pytest.importorskip('numpy', reason='install the existing voice runtime requirements for the voice slice')
    from src.services.voice_booking.contracts import AudioReply, SttResult
    from src.services.voice_booking.host import VoiceHost, _VoiceCall
    from src.services.voice_booking.voice_pcm import pcm_to_wav
    from tests.test_api.test_voice_booking_graph import VoiceBookingGraphTests

    records, exporter = installed()
    fixture = VoiceBookingGraphTests()
    fixture.setUp()
    phrase = 'Từ Công viên Thống Nhất đến Hồ Gươm'
    fixture.outputs[phrase] = {'intent': 'BOOK', 'pickup': 'Công viên Thống Nhất',
                               'dropoff': 'Hồ Gươm', 'evidence': phrase}
    fixture.outputs['Đúng rồi'] = {'action': 'CONFIRM', 'evidence': 'Đúng rồi'}
    ticket = SimpleNamespace(actor_id=fixture.customer, call_id=fixture.call, role='CUSTOMER')
    backend = Mock()
    backend.state.side_effect = lambda *_: ({**fixture.backend.tool('read_call', {}), 'last_event_seq': 0}, [])
    backend.final.return_value = True
    stt = SimpleNamespace(transcribe=AsyncMock(side_effect=[
        SttResult(phrase, 'vi', .1, 1, 'fixture', 'fixture'),
        SttResult('Đúng rồi', 'vi', .1, 1, 'fixture', 'fixture'),
        SttResult('', 'vi', .1, 1, 'fixture', 'fixture'),
    ]))
    tts = SimpleNamespace(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(640)).wav)))
    host = VoiceHost(backend, fixture.graph, stt, tts, origins=set(), detector_factory=Mock())
    call = _VoiceCall(host, ticket, SimpleNamespace(send_json=AsyncMock()))
    await call.sync()
    for _ in range(2):
        await call.process((uuid4(), 0, bytes(640), None, False))
        await asyncio.gather(*call.tasks)
        receipt = {
            'response_id': str(call.response.id), 'audio_epoch': call.response.epoch,
            'stage': 'first_received', 'clock': 'browser_monotonic', 'since_speech_end_ms': 350,
        }
        call.observe_client_playback({**receipt, 'audio_epoch': receipt['audio_epoch'] + 1})
        call.observe_client_playback(receipt)
        call.observe_client_playback(receipt)

    spans = exporter.get_finished_spans()
    roots = [item for item in spans if item.name == 'voice.turn']
    assert len(roots) == 2 and len({item.context.trace_id for item in roots}) == 2
    for root in roots:
        trace_id = f'{root.context.trace_id:032x}'
        events = [event for event in records if event.get('trace_id') == trace_id]
        assert [event['node'] for event in events if event['event'] == 'graph.node'] == ['read_call', 'interpret', 'booking']
        assert any(event['event'] == 'graph.decision' and event['edge'] == 'booking' for event in events)
        chunk = next(event for event in events if event['event'] == 'voice.first_chunk')
        assert chunk['response_ref'] and chunk['elapsed_ms'] >= 0
        receipt, = [event for event in events if event['event'] == 'voice.client.playback']
        assert receipt['response_ref'] == chunk['response_ref'] and receipt['since_speech_end_ms'] == 350
        assert {'voice.stt', 'voice.graph', 'voice.tts', 'client.audio.first_received'} <= {
            span.name for span in spans if span.context.trace_id == root.context.trace_id
        }
        assert next(event for event in events if event['event'] == 'voice.turn.end')['outcome'] == 'reply_started'
    starts = [event for event in records if event['event'] == 'voice.turn.begin']
    assert len({event['session_ref'] for event in starts}) == 1
    assert len({event['turn_ref'] for event in starts}) == 2
    serialized = json.dumps(records, ensure_ascii=False) + ''.join(item.to_json() for item in exporter.get_finished_spans())
    assert phrase not in serialized and 'Hồ Gươm' not in serialized and not fixture.backend.bookings
    await call.process((uuid4(), 0, bytes(640), None, False))
    assert [event['outcome'] for event in records if event['event'] == 'voice.turn.end'] == [
        'reply_started', 'reply_started', 'no_usable_text',
    ]


def test_signed_synthetic_marker_is_bound_to_call_and_expires(installed, monkeypatch):
    import hmac

    records, _ = installed()
    monkeypatch.setattr(runtime.time, 'time', lambda: 1796460000)
    call_id = uuid4()

    def marker(timestamp):
        value = str(timestamp)
        mac = hmac.digest(b'qa-key', b'synthetic:' + call_id.bytes + value.encode(), 'sha256').hex()
        return f'{value}.{mac}'

    def turn(current_call, proof):
        with runtime.authenticated_call(current_call, proof):
            with runtime.voice_turn(current_call, uuid4(), 0):
                pass

    proof = marker(1796460000)
    turn(call_id, proof)
    turn(uuid4(), proof)
    turn(call_id, marker(1796459699))
    turn(call_id, '')
    starts = [event for event in records if event['event'] == 'voice.turn.begin']
    assert [event['traffic'] for event in starts] == ['synthetic', 'normal', 'normal', 'normal']
    assert proof not in repr(records)



def test_client_markers_and_accepted_ack_export_after_turn_scope_is_closed(installed):
    records, exporter = installed()
    with runtime.voice_turn(uuid4(), uuid4(), 3, measurements={'queue_ms': 5}, speech_end=800):
        response = runtime.new_response_trace(uuid4(), uuid4())
        assert runtime.speech_end_sample() == 800
        with runtime.playback(uuid4(), response):
            runtime.marker('voice.first_chunk')
    with runtime.response_context(response, stage='voice.playback.accepted_ack'):
        runtime.marker('voice.playback.completed')
    runtime.client_playback(response, {
        'stage': 'playback_completed', 'clock': 'audio_output_estimate',
        'since_first_received_ms': 2300, 'since_speech_end_ms': 3000, 'raw_text': 'private',
    })

    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert spans['voice.playback.accepted_ack'].parent.span_id == spans['voice.playback'].context.span_id
    assert spans['client.playback.completed'].context.trace_id == spans['voice.turn'].context.trace_id
    by_event = {record['event']: record for record in records}
    assert by_event['voice.turn.begin']['queue_ms'] == 5
    assert by_event['voice.client.playback']['since_speech_end_ms'] == 3000
    assert by_event['voice.playback.completed']['trace_id'] == by_event['voice.first_chunk']['trace_id']
    assert 'private' not in json.dumps(records)
