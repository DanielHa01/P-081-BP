import json
from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON, ParentBased

from src.gsm import livekit_api
from src.observability import native, outcomes, runtime, worker


def test_worker_uses_api_trace_and_projects_only_numeric_metadata(monkeypatch):
    monkeypatch.setenv('GSM_NATIVE_RELEASE_ENVIRONMENT', 'production')
    monkeypatch.setenv('GSM_LIVEKIT_WORKER_TOKEN', 'fixture-not-for-authentication' * 2)
    exporter = InMemorySpanExporter()
    provider = TracerProvider(sampler=ParentBased(ALWAYS_ON))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    log = []
    tracer = provider.get_tracer('test')
    project = 'gsm-test'
    settings = runtime.Telemetry(tracer, log.append, 'a' * 40, b'fixture-key', project=project)
    monkeypatch.setattr(runtime, '_runtime', settings)
    call, turn, response, session = (uuid4() for _ in range(4))
    with runtime.voice_turn(call, turn, 4):
        with runtime.phase('graph.route_verification'):
            outcomes.timing_event('graph.route_verification.deny', transcript='private-consent-detail')
        runtime.native_event('reply_prepared', call, session, response_id=response, generation=2, audio_epoch=4)
        link = runtime.native_trace_link(runtime.current_turn())
    sink = SimpleNamespace(write=log.append)
    operational = worker.OperationalWorker(sink, tracer, provider, native.correlation_key(), 'a' * 40,
                                           'production', project)
    operational.emit(SimpleNamespace(session_id=session), 'tts_synthesis_done', {
        'trace_link': link, 'elapsed_ms': 73.25, 'generation': 2, 'audio_epoch': 4, 'response_id': str(response),
        'text': 'private-transcript of 0901234567', 'reason': 'private-address', 'chunks': 13,
        'pcm': b'raw-audio', 'characters': 'private-transcript', 'pcm_bytes': float('nan'),
    })
    operational.emit(SimpleNamespace(session_id=session), 'unknown_event', {'text': 'private-transcript'})
    api = next(row for row in log if row['event'] == 'voice.native')
    assert any(row['event'] == 'safety.decision' and row['stage'] == 'graph.route_verification.deny' for row in log)
    child = log[-1]
    assert child['event'] == 'worker.tts_synthesis_done'
    for key in ('rtc_ref', 'native_response_ref', 'generation', 'audio_epoch', 'logging.googleapis.com/trace'):
        assert child[key] == api[key]
    assert child['logging.googleapis.com/trace_sampled'] is True
    span = next(span for span in exporter.get_finished_spans() if span.name == 'worker.tts.synthesis')
    assert span.parent is not None and span.parent.is_remote
    assert span.end_time - span.start_time == 73_250_000
    serialized = json.dumps(log)
    assert all(value not in serialized for value in (
        str(call), str(turn), str(response), str(session), 'private-', '0901234567', 'raw-audio', link,
    ))


def test_native_client_diagnostics_rejects_unowned_stale_wrong_origin_and_payload(monkeypatch):
    api = livekit_api
    app = FastAPI()
    app.include_router(api.router, prefix='/api/v1')
    origin = 'https://voice.example.test'
    session, call, response = uuid4(), uuid4(), uuid4()
    monkeypatch.setenv('GSM_VOICE_PILOT_CAPTION_ORIGIN', origin)
    monkeypatch.setattr(runtime, 'native_enabled', lambda: True)
    monkeypatch.setattr(api.semantic, 'channel', lambda: None)
    monkeypatch.setattr(api, '_DIAG_TOTAL', api._Window(100, 10))
    monkeypatch.setattr(api, '_DIAG_SESSIONS', {})
    monkeypatch.setattr(api, 'connect', lambda: nullcontext(object()))
    monkeypatch.setattr(api, 'actor_for', lambda *_: {'id': uuid4(), 'role': 'CUSTOMER'})
    recorded = []
    monkeypatch.setattr(runtime, 'native_event', lambda *args, **kwargs: recorded.append((args, kwargs)))
    monkeypatch.setattr(runtime, 'response_context', lambda *_, **__: nullcontext())
    owner = {'audio_epoch': 3}
    monkeypatch.setattr(api, 'row', lambda _, sql, cid, actor, sid: owner if cid == call and sid == session else None)
    app.state.rtc_native_calls = {
        call: SimpleNamespace(scope=SimpleNamespace(session_id=session), last_response_id=response,
                              response_trace=SimpleNamespace(turn=SimpleNamespace(epoch=3)))
    }
    body = {'session_id': str(session), 'audio_epoch': 3, 'response_id': str(response),
            'events': [{'kind': 'rtp_first_playout', 'elapsed_ms': 161}]}
    url = f'/api/v1/calls/{call}/livekit/client-diagnostics'
    with TestClient(app) as client:
        def send(**changes):
            return client.post(url, headers={'origin': origin}, json=body | changes)

        assert client.post(url, headers={'origin': 'https://other.example.test'}, json=body).status_code == 404
        assert send(session_id=str(uuid4())).status_code == 409
        assert send(audio_epoch=2).status_code == 409
        assert send(events=[{'kind': 'rtp_first_playout', 'elapsed_ms': 1, 'text': 'secret'}]).status_code == 422
        assert send(events=[{'kind': 'heartbeat_retry', 'elapsed_ms': 1}]).status_code == 422
        assert send(response_id=str(uuid4())).status_code == 204
        owner['audio_epoch'] = 4
        assert send(audio_epoch=4).status_code == 204
        assert not recorded
        owner['audio_epoch'] = 3
        assert send().status_code == 204
        (args, fields), = recorded
        assert args == ('client_observation', call, session)
        assert fields['response_id'] == response and fields['audio_epoch'] == 3
        assert fields['client'].elapsed_ms == 161


def test_only_qa_can_install_sample_level_microphone_meter(monkeypatch):
    from src.services.livekit_worker.native_baseline import NativeBaseline

    monkeypatch.setattr(worker, 'get', lambda: SimpleNamespace(qa_grants=False))
    assert NativeBaseline.mic_ingress_processor(object()) is None
