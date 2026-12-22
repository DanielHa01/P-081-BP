from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts.voice_inspector import URL, install
from src.services.voice_booking.timing import binding, detail, instant, set_inspector


def test_closed_and_overlapping_calls_are_captured_before_viewer_opens(monkeypatch, caplog):
    monkeypatch.setenv("GSM_VOICE_TRACE", "1")
    caplog.set_level("INFO", logger="uvicorn.error.gsm_voice_timing")
    app = FastAPI()
    install(app, port=8050)
    calls = [uuid4(), uuid4()]
    try:
        for call_id in calls:
            with binding(call_id=call_id, turn_id=uuid4()):
                instant("voice.session.ready")
                detail("voice.stt_detail", transcript="private fixture", token="never collect")
                detail("graph.state_detail", waiting_for="ROUTE", route_confirmed=False)
                detail("graph.decision_detail", intent="BOOK", action="CONTINUE", accepted=True)
        for call_id in calls:
            with binding(call_id=call_id):
                instant("voice.session.closed")
        with TestClient(app, base_url="http://127.0.0.1:8050", client=("127.0.0.1", 41000)) as client:
            assert client.get(URL + "/state").status_code == 403
            assert client.get(URL).status_code == 200
            for headers in ({"Host": "example.test"}, {"Sec-Fetch-Site": "cross-site"}, {"Origin": "http://example.test"}):
                assert client.get(URL + "/state", headers=headers).status_code in (403, 404)
            result = client.get(URL + "/state")
            assert result.headers["cache-control"] == "no-store"
            assert result.json()["automatic"] is True
            rows = result.json()["rows"]
            for call_id in calls:
                private = [r["details"] for r in rows if r["call_id"] == str(call_id) and "details" in r]
                assert private == [{"transcript": "private fixture"}, {"waiting_for": "ROUTE", "route_confirmed": False},
                                   {"intent": "BOOK", "action": "CONTINUE", "accepted": True}]
        assert "private fixture" not in caplog.text
    finally:
        set_inspector(None, None)


def test_secondary_redirects_and_only_shares_live_rows_with_dashboard(tmp_path):
    app = FastAPI()
    key = "k" * 32
    history = tmp_path / "history.log"
    history.write_text('GSM_VOICE_TRACE {"stage":"voice.stt","at_unix_ms":100}\n', encoding="utf-8")
    inspector = install(app, port=8006, product_port=5177, history=history, dashboard_port=8005, peer_key=key)
    try:
        inspector.observe_detail({"call_id": "call", "stage": "voice.text_detail"}, {"transcript": "typed fixture"})
        with TestClient(app, base_url="http://127.0.0.1:8006", client=("127.0.0.1", 41000)) as client:
            assert client.get(URL, follow_redirects=False).headers["location"] == "http://127.0.0.1:8005" + URL
            assert client.get(URL + "/source").status_code == 403
            assert client.get(URL + "/state").status_code == 403
            rows = client.get(URL + "/source", headers={"X-Inspector-Key": key}).json()["rows"]
            assert len(rows) == 1 and rows[0]["profile"] == "5177 live"
    finally:
        set_inspector(None, None)
