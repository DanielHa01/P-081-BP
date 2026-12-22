"""Worker semantic telemetry: no record of any kind for an RTC session without a confirmed grant (offline)."""

import asyncio
import sys
import types
from types import SimpleNamespace

import pytest

try:
    from src.observability import (
        semantic,  # real core, once integrated
        worker,
    )
except ImportError:  # pragma: no cover - interim stubs so the worker module imports offline
    semantic = types.ModuleType('src.observability.semantic')
    semantic.MAX_RECORD_BYTES = 8192
    semantic.Channel = object
    semantic.write = lambda channel, event, allowed, fields, ids=None, extra=None: channel.records.append(
        (event, {k: v for k, v in fields.items() if k in allowed}))
    exporter = types.ModuleType('src.observability.exporter')
    exporter.build_exporter = exporter.validate_endpoint = lambda *a, **k: None
    sys.modules['src.observability.semantic'] = semantic
    sys.modules['src.observability.exporter'] = exporter
    import src.observability as _pkg
    _pkg.semantic = semantic
    from src.observability import worker


class Channel:
    def __init__(self):
        self.records = []

    def bump(self, name):
        pass


class Tracer:
    def start_as_current_span(self, *a, **k):
        import contextlib
        return contextlib.nullcontext()


@pytest.fixture
def telemetry(monkeypatch):
    chan = Channel()
    monkeypatch.setattr(worker.semantic, 'write', lambda c, e, a, f, ids=None, extra=None: c.records.append((e, dict(f))))
    return worker.WorkerTelemetry(chan, Tracer(), None), chan, SimpleNamespace(session_id='s1', call_session_id='c1')


def test_no_grant_writes_nothing_even_metadata(telemetry):
    tele, chan, scope = telemetry
    tele.emit(scope, 'vad_start', {'generation': 1})
    tele.emit(scope, 'final', {'generation': 1, 'text': 'hello'})
    assert chan.records == []


def test_grant_is_per_session_and_expires(telemetry, monkeypatch):
    tele, chan, scope = telemetry
    clock = [100.0]
    monkeypatch.setattr(worker.time, 'monotonic', lambda: clock[0])
    tele.grant_until['s1'] = 104.0
    tele.emit(scope, 'vad_start', {'generation': 1})
    tele.emit(SimpleNamespace(session_id='other', call_session_id='c1'), 'vad_start', {'generation': 1})
    clock[0] = 104.5
    tele.emit(scope, 'vad_end', {'generation': 1})
    assert [event for event, _ in chan.records] == ['vad_start']


def test_text_needs_flag_and_grant(telemetry, monkeypatch):
    tele, chan, scope = telemetry
    tele.grant_until['s1'] = worker.time.monotonic() + 60
    monkeypatch.delenv('GSM_LIVEKIT_SEMANTIC_CONTENT', raising=False)
    tele.emit(scope, 'final', {'generation': 1, 'text': 'secret'})
    monkeypatch.setenv('GSM_LIVEKIT_SEMANTIC_CONTENT', '1')
    tele.emit(scope, 'final', {'generation': 2, 'text': 'shown'})
    assert 'text' not in chan.records[0][1] and chan.records[0][1]['text_len'] == 6
    assert chan.records[1][1]['text'] == 'shown'


def test_grant_loop_runs_without_content_flag_and_clears(telemetry, monkeypatch):
    tele, _, _ = telemetry
    monkeypatch.delenv('GSM_LIVEKIT_SEMANTIC_CONTENT', raising=False)

    class Response:
        status = 200
        async def json(self): return {'content': True}
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

    client = SimpleNamespace(get=lambda *a, **k: Response())

    async def run():
        task = asyncio.create_task(tele.grant_loop(client, 'http://x', 't', 'c1', 's1'))
        await asyncio.sleep(0.05)
        assert tele.granted('s1')
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert not tele.granted('s1')

    asyncio.run(run())


@pytest.mark.parametrize('raw,expected', [(None, 86400), ('1', 3600), ('168', 604800)])
def test_retention_hours(monkeypatch, raw, expected):
    monkeypatch.delenv('GSM_OBS_SEMANTIC_RETENTION_HOURS', raising=False)
    if raw:
        monkeypatch.setenv('GSM_OBS_SEMANTIC_RETENTION_HOURS', raw)
    assert worker.retention_seconds() == expected


@pytest.mark.parametrize('raw', ['0', '169', 'x', '-1', ''])
def test_retention_rejects_out_of_range(monkeypatch, raw):
    monkeypatch.setenv('GSM_OBS_SEMANTIC_RETENTION_HOURS', raw)
    with pytest.raises(ValueError):
        worker.retention_seconds()
