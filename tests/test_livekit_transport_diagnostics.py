"""Offline transport-only checks for the QA client-diagnostics route (no database, no providers, no network)."""

import importlib
import sys
import types
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

try:  # the real core module once the semantic lane lands; otherwise a minimal recorder with the same surface
    from src.observability import semantic
except ImportError:  # pragma: no cover - interim, offline-only
    semantic = types.ModuleType('src.observability.semantic')
    semantic._chan = None
    semantic.channel = lambda: semantic._chan
    semantic.emit = lambda event, **fields: semantic._chan.events.append((event, fields))
    sys.modules['src.observability.semantic'] = semantic
    import src.observability as _pkg
    _pkg.semantic = semantic

api = importlib.import_module('src.gsm.livekit_api')


class Recorder:
    events: list

    def __init__(self):
        self.events = []


@pytest.fixture
def client(monkeypatch):
    rec = Recorder()
    monkeypatch.setattr(api.semantic, 'channel', lambda: rec)
    monkeypatch.setattr(api.semantic, 'emit', lambda event, **fields: rec.events.append((event, fields)))
    monkeypatch.setattr(api, '_DIAG_TOTAL', api._Window(200, 10))
    monkeypatch.setattr(api, '_DIAG_SESSIONS', {})
    def no_database():
        raise api.DatabaseError('offline')

    monkeypatch.setattr(api, 'connect', no_database)
    app = FastAPI()
    app.include_router(api.qa_router, prefix='/api/v1')
    return TestClient(app), rec


def body(**extra):
    return {'session_id': str(uuid4()), 'events': [{'kind': 'playback', 'state': 'started', 'value': 1}], **extra}


def test_disabled_channel_hides_route(monkeypatch):
    monkeypatch.setattr(api.semantic, 'channel', lambda: None)
    app = FastAPI()
    app.include_router(api.qa_router, prefix='/api/v1')
    assert TestClient(app).post(f'/api/v1/calls/{uuid4()}/livekit/client-diagnostics', json=body()).status_code == 404


def test_rejects_oversized_unknown_and_free_text(client):
    http, rec = client
    url = f'/api/v1/calls/{uuid4()}/livekit/client-diagnostics'
    assert http.post(url, content=b'x' * (api.DIAG_MAX_BYTES + 1)).status_code == 413
    bad = body()
    bad['events'][0]['message'] = 'raw text'
    assert http.post(url, json=bad).status_code == 422
    bad = body()
    bad['events'][0]['state'] = 'free-form'
    assert http.post(url, json=bad).status_code == 422
    assert http.post(url, json={**body(), 'events': []}).status_code == 422
    assert rec.events == []


def test_throttles_before_database_access(client):
    http, _ = client
    url = f'/api/v1/calls/{uuid4()}/livekit/client-diagnostics'
    sid = str(uuid4())
    codes = [http.post(url, json={'session_id': sid, 'events': [{'kind': 'ui'}]}).status_code for _ in range(25)]
    assert set(codes[:20]) == {503} and codes[20:] == [429] * 5
