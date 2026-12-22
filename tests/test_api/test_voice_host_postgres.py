"""Run the ASGI voice protocol against the real GSM transaction services."""

import base64
import io
import json
import os
import socket
import subprocess
import time
import wave
from collections import deque
from pathlib import Path
from threading import Thread
from urllib.error import URLError
from urllib.request import urlopen
from uuid import UUID, uuid4

import anyio
import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.agents.voice_booking_graph import VoiceBookingGraph
from src.config import get_settings
from src.gsm import bookings, provider_http
from src.gsm.api import router
from src.gsm.auth import GsmError
from src.gsm.db import connect
from src.gsm.state import digest
from src.gsm.voice_text import spoken_fare_vnd, spoken_route_labels, spoken_vehicle
from src.main import voice_stream
from src.services.voice_booking.audio import SileroStream
from src.services.voice_booking.contracts import AudioReply, ServiceError, SttResult
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.host import OPENING_PROMPT, PATH, GsmVoiceStore, VoiceHost, _VoiceCall
from tests.test_api.test_gsm_maps_postgres import maps as maps_fixture
from tests.test_api.test_gsm_postgres import CUSTOMER, PASSWORD, create_call, login, post
from tests.test_api.test_gsm_postgres import client as postgres_client
from tests.test_api.test_gsm_vietmap_postgres import autocomplete_rows, feature
from tests.test_api.test_voice_booking_graph import address_update, booking_meaning

client = postgres_client
maps = maps_fixture
ORIGIN = "http://127.0.0.1:5173"
PCM = base64.b64encode(bytes(640)).decode()


@pytest.mark.parametrize(("lose_result", "structured"), [(False, False), (True, False), (False, True)])
def test_live_ticket_audio_drain_barge_in_and_booking_share_postgres(client, maps, monkeypatch, lose_result, structured):
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "VOICE_FIRST")
    monkeypatch.setattr(settings, "gsm_voice_ws_url", "ws://127.0.0.1:58082/api/v1/voice-stream")
    auth = login(client, CUSTOMER)
    call_id = create_call(client, auth, "LIVE")
    issued = post(client, f"/calls/{call_id}/stream-tickets", auth)
    assert issued.status_code == 200
    ticket = issued.json()["data"]["ticket"]

    first = "Hồ Gươm đến Ga Hà Nội"
    customer_lines = deque([first, "đúng rồi", "ờ cái đó", "xe máy", "ừ", "vâng"])
    status_question = "Chuyến xe đã đặt được chưa?"
    if lose_result:
        customer_lines.append(status_question)
    decisions = {
        first: {"intent": "BOOK", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"},
        "đúng rồi": {"action": "CONFIRM"},
        "ờ cái đó": {"intent": "OTHER", "action": "UNCLEAR"},
        "xe máy": booking_meaning(operation="SET", category="MOTORBIKE", vehicle_evidence="xe máy"),
        "ừ": booking_meaning("AFFIRM", "BOOKING_OFFER", "ừ"),
        "vâng": booking_meaning("AFFIRM", "BOOKING_OFFER", "vâng"),
        status_question: {"intent": "CONTINUE"},
    }
    spoken = []
    stt_audio = []

    class Stt:
        async def transcribe(self, audio):
            with wave.open(io.BytesIO(audio.wav), "rb") as source:
                assert source.getframerate() == 16000
                stt_audio.append(source.getnframes())
            return SttResult(customer_lines.popleft(), "vi", .16, 1, "double", "double")

    class Tts:
        async def synthesize(self, text):
            spoken.append(text)
            data = io.BytesIO()
            with wave.open(data, "wb") as target:
                target.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                target.writeframes(bytes(640))
            return AudioReply(data.getvalue(), "audio/wav")

    backend = GsmVoiceBackend()
    submitted, reconciled = [], []
    if lose_result:
        confirm = backend.confirm
        reconcile = backend.reconcile_booking

        def lose_booking_result(turn, presentation, receipt):
            result = confirm(turn, presentation, receipt)
            if presentation.binding["purpose"] == "BOOKING":
                submitted.append(presentation.binding["confirmation_request_id"])
                assert result["status"] == "CONFIRMED"
                raise GsmError(503, "OPERATION_OUTCOME_UNKNOWN", "Fixture lost the committed result.")
            return result

        def reconcile_original(turn, key):
            reconciled.append(key)
            return reconcile(turn, key)

        monkeypatch.setattr(backend, "confirm", lose_booking_result)
        monkeypatch.setattr(backend, "reconcile_booking", reconcile_original)

    def interpret(text, _context):
        decision = {"evidence": text, **booking_meaning(), **decisions[text]}
        if not structured:
            return decision
        keep = {**address_update(), "resolution": None}
        updates = {"pickup": keep, "dropoff": keep}
        if text == first:
            updates = {
                role: {**address_update("SET", query=decision.pop(role), evidence=text), "resolution": "REPLACE"}
                for role in updates
            }
        if text == "đúng rồi":
            decision["booking_consent"] = {"act": "AFFIRM", "target": "ROUTE", "evidence": text}
        return {**decision, "dialogue_control": "CONTINUE", "route_updates": updates}

    graph = VoiceBookingGraph(interpret, backend, verify_booking_consent=lambda _text, _rider: "AUTHORIZE",
                              structured_dialogue=structured)
    host = VoiceHost(
        GsmVoiceStore(), graph, Stt(), Tts(), origins={ORIGIN}, auto_barge_in=True,
        detector_factory=lambda: SileroStream(online=True, score=lambda _: .8),
        opening_prompt=OPENING_PROMPT,
    )
    app = FastAPI()
    app.add_api_websocket_route(PATH, host.handle)

    def send(socket, kind, **payload):
        socket.send_json({
            "version": "1.0", "type": f"client.{kind}", "event_id": str(uuid4()),
            "call_session_id": call_id, "payload": payload,
        })

    def read(socket, kind):
        expected = f"server.{kind}"
        seen = []

        async def receive():
            # TestClient's synchronous receive_json has no timeout. Read its
            # ASGI stream on the portal so AnyIO can cancel a missing frame.
            with anyio.fail_after(10):
                for _ in range(32):
                    message = await socket._send_rx.receive()
                    if message["type"] == "websocket.close":
                        raise WebSocketDisconnect(message.get("code", 1000), message.get("reason"))
                    event = json.loads(message["text"])
                    assert event["type"] != "server.error", event["payload"]
                    if event["type"] == expected:
                        return event["payload"]
                    seen.append(event["type"])
            pytest.fail(f"Expected {expected} after 32 frames, received {seen}")

        try:
            return socket.portal.call(receive)
        except TimeoutError:
            pytest.fail(f"Timed out after 10s waiting for {expected}, received {seen}", pytrace=False)

    def utterance(socket):
        turn = str(uuid4())
        send(socket, "audio.start", turn_id=turn)
        for index in range(8):
            send(socket, "audio.append", turn_id=turn, chunk_index=index, pcm_s16le_base64=PCM)
        send(socket, "audio.commit", turn_id=turn, last_chunk_index=7)
        final = read(socket, "transcript.final")
        assert final["turn_id"] == turn
        assert final["text_redacted"] == "[redacted]"
        return read(socket, "response.finished")

    with TestClient(app) as ws_client:
        with ws_client.websocket_connect(PATH, headers={"Origin": ORIGIN}) as socket:
            send(socket, "session.start", ticket=ticket, resume_after_seq=0)
            assert read(socket, "session.ready")["actor_role"] == "CUSTOMER"
            opening = read(socket, "response.finished")
            assert spoken == [OPENING_PROMPT] and not stt_audio
            send(socket, "playback.finished", **opening)
            route = utterance(socket)
            send(socket, "playback.finished", **route)
            quote = utterance(socket)
            send(socket, "playback.finished", **quote)
            clarify = utterance(socket)
            assert "loại xe" in spoken[-1] and "đồng" not in spoken[-1]
            send(socket, "playback.finished", **clarify)
            stale = utterance(socket)
            interruption = {key: stale[key] for key in ("response_id", "audio_epoch")}
            send(socket, "interrupt", **interruption)
            send(socket, "interrupt", **interruption)
            assert read(socket, "audio.cancelled")["audio_epoch"] == 1
            send(socket, "playback.finished", **stale)
            repeat = utterance(socket)
            with connect() as db:
                assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0
            send(socket, "playback.finished", **repeat)
            booking = utterance(socket)
            with connect() as db:
                assert db.execute("SELECT status FROM call_sessions WHERE id=%s", (call_id,)).fetchone()["status"] == "ACTIVE"
                if structured:
                    assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 1, spoken[-1]
            send(socket, "playback.finished", **booking)
            if not lose_result:
                read(socket, "state.updated")
        if lose_result:
            assert "đang kiểm tra kết quả" in spoken[-1]
            fresh = post(client, f"/calls/{call_id}/stream-tickets", auth)
            assert fresh.status_code == 200
            new_ticket = fresh.json()["data"]
            with ws_client.websocket_connect(PATH, headers={"Origin": ORIGIN}) as socket:
                send(socket, "session.start", ticket=new_ticket["ticket"], resume_after_seq=new_ticket["resume_after_seq"])
                assert read(socket, "session.ready")["actor_role"] == "CUSTOMER"
                send(socket, "playback.finished", **repeat)
                recovered = utterance(socket)
                send(socket, "playback.finished", **recovered)
                read(socket, "state.updated")
            assert reconciled == submitted and len(submitted) == 1
        with pytest.raises(WebSocketDisconnect) as replayed:
            with ws_client.websocket_connect(PATH, headers={"Origin": ORIGIN}) as socket:
                send(socket, "session.start", ticket=ticket, resume_after_seq=0)
                socket.receive_json()
        assert replayed.value.code == 1008

    with connect() as db:
        record, = db.execute(
            "SELECT booking_code, status, dispatch_mode FROM bookings WHERE call_session_id=%s", (call_id,),
        ).fetchall()
        assert record["status"] == "CONFIRMED" and record["dispatch_mode"] == "SIMULATED"
        assert db.execute("SELECT status FROM call_sessions WHERE id=%s", (call_id,)).fetchone()["status"] == "ENDED"
        assert "Mã chuyến đang hiện trên màn hình" in spoken[-1]
        assert record["booking_code"] not in spoken[-1]
        assert db.execute(
            "SELECT count(*) AS n FROM call_events WHERE call_session_id=%s AND event_type='server.audio.cancelled'",
            (UUID(call_id),),
        ).fetchone()["n"] == 1
        assert db.execute(
            "SELECT count(*) AS n FROM call_events WHERE call_session_id=%s AND event_type='internal.voice.opening'",
            (UUID(call_id),),
        ).fetchone()["n"] == 1
    assert not customer_lines
    assert len(stt_audio) == (7 if lose_result else 6) and min(stt_audio) > 0
    assert {kind for kind, *_ in maps} == {"SEARCH", "PLACE", "DRIVE", "TWO_WHEELER"}


def test_socket_ready_resync_does_not_require_draining_a_long_journal(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "VOICE_FIRST")
    monkeypatch.setattr(settings, "gsm_voice_ws_url", "ws://127.0.0.1:58082/api/v1/voice-stream")
    auth = login(client, CUSTOMER)
    call_id = create_call(client, auth, "LIVE")
    with connect() as db:
        db.execute(
            """INSERT INTO call_events (id,call_session_id,seq,event_type,context_revision,audio_epoch,payload_redacted)
               SELECT gen_random_uuid(), %s, n, 'server.state.updated', 0, 0,
                      '{"resource":"CALL","context_revision":0,"audio_epoch":0}'::jsonb
                 FROM generate_series(10, 215) AS n""",
            (call_id,),
        )
    issued = post(client, f"/calls/{call_id}/stream-tickets", auth)
    assert issued.status_code == 200
    data = issued.json()["data"]
    assert data["resume_after_seq"] == 215
    host = VoiceHost(
        GsmVoiceStore(), VoiceBookingGraph(lambda _text, _context: {}, GsmVoiceBackend()), None, None,
        origins={ORIGIN}, detector_factory=lambda: SileroStream(online=True, score=lambda _: .1),
    )
    app = FastAPI()
    app.add_api_websocket_route(PATH, host.handle)
    with TestClient(app).websocket_connect(PATH, headers={"Origin": ORIGIN}) as socket:
        socket.send_json({
            "version": "1.0", "type": "client.session.start", "event_id": str(uuid4()),
            "call_session_id": call_id, "payload": {"ticket": data["ticket"], "resume_after_seq": 0},
        })
        event = socket.receive_json()
        assert event["type"] == "server.session.ready"
        assert event["payload"]["last_event_seq"] == 215
        assert event["payload"]["replay_status"] == "RESYNC_REQUIRED"


def _server_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_http(url, process):
    for _ in range(150):
        if process.poll() is not None:
            pytest.fail("Vite exited before serving the test frontend")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(.1)
    pytest.fail("Vite did not start")


@pytest.mark.skipif(os.getenv("GSM_VOICE_BROWSER_TEST") != "1", reason="Opt in with Chromium and npm ci installed")
@pytest.mark.parametrize("scenario", ["barge-in", "happy-path", "final-tts-error", "screen-consent", "legacy-screen-consent", "route-timeout"])
def test_real_browser_voice_and_postgres(client, maps, monkeypatch, scenario):
    happy_path = scenario in {"happy-path", "final-tts-error"}
    screen_consent = scenario.endswith("screen-consent")
    legacy = scenario == "legacy-screen-consent"
    route_timeout = scenario == "route-timeout"
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    port, ui_port = _server_port(), _server_port()
    origin, api, voice_origin = (
        f"http://127.0.0.1:{ui_port}", f"http://127.0.0.1:{port}", f"ws://127.0.0.1:{port}",
    )
    settings = get_settings()
    monkeypatch.setattr(settings, "cors_origins", origin)
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "VOICE_FIRST")
    monkeypatch.setattr(settings, "gsm_voice_ws_url", voice_origin + PATH)

    route_fixture = provider_http.send

    resolved = {}

    def map_response(method, url, *, headers, body, params):
        if "/place/v4" in url:
            return httpx.Response(200, json=resolved[params["refid"]], request=httpx.Request(method, url))
        if "/autocomplete/v4" not in url:
            if route_timeout and ("/directions/" in url or "/route" in url):
                time.sleep(.35)
            return route_fixture(method, url, headers=headers, body=body, params=params)
        query = params["text"]
        index, latitude = {
            "Hồ Gươm": (1, 21.028), "Ga Hà Nội": (2, 21.025), "Tràng Tiền": (3, 21.024),
            "Hồ Hoàn Kiếm": (5, 21.028), "Nhà hát Lớn": (6, 21.024),
        }[query]
        features = [feature(index, query, latitude, 105.85)]
        if legacy:
            features[0]["display"] = {
                "Hồ Hoàn Kiếm": "Phường Hàng Trống, Hà Nội, 11000, Việt Nam",
                "Nhà hát Lớn": "1 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội, 11000, Việt Nam",
            }[query]
        if happy_path and query == "Hồ Gươm":
            alternative = feature(4, "Hồ Gươm", 21.027, 105.851)
            alternative["display"] = "Hồ Gươm phía Hàng Khay, Hà Nội"
            features.append(alternative)
        resolved.update({item["ref_id"]: item for item in features})
        data = autocomplete_rows(features)
        return httpx.Response(200, json=data, request=httpx.Request(method, url))

    monkeypatch.setattr(provider_http, "send", map_response)
    if legacy:
        create_confirmation = bookings.create_confirmation

        def create_legacy_confirmation(db, actor, call_id, body):
            confirmation = create_confirmation(db, actor, call_id, body)
            quote = db.execute("SELECT pickup, dropoff FROM quotes WHERE id=%s", (confirmation["quote_id"],)).fetchone()
            legacy_text = ("Đặt cho mình | " + quote["pickup"]["display_address"] + " → "
                           + quote["dropoff"]["display_address"] + " | Xe máy (MOTORBIKE) | "
                           + f"{confirmation['amount_vnd']:,} VND (PROJECT_DEMO)")
            # Migrated consent can preserve a hash that predates the frozen display text.
            legacy_hash = digest({"legacy": legacy_text})
            db.execute("UPDATE confirmation_requests SET summary_text=%s, summary_hash=%s, summary_version=1 WHERE id=%s",
                       (legacy_text, legacy_hash, confirmation["confirmation_request_id"]))
            return {**confirmation, "summary_text": legacy_text, "summary_hash": legacy_hash}

        monkeypatch.setattr(bookings, "create_confirmation", create_legacy_confirmation)
    if route_timeout:
        interpretations = deque([
            ("Đặt xe từ Hồ Gươm đến Ga Hà Nội", {"intent": "BOOK", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"}),
            ("Đúng rồi", {"action": "CONFIRM"}),
            ("Lấy xe máy nhé", booking_meaning(operation="SET", category="MOTORBIKE", vehicle_evidence="Lấy xe máy")),
        ])
    elif happy_path:
        interpretations = deque([
            ("Đặt xe máy từ Hồ Gươm đến Ga Hà Nội", {
                "intent": "BOOK", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội",
                **booking_meaning(operation="SET", category="MOTORBIKE", vehicle_evidence="Đặt xe máy"),
            }),
            ("chọn số hai", None),  # The played shortlist resolves this utterance before NLU.
            ("đúng vậy", {"action": "CONFIRM"}),
            ("Có", booking_meaning("AFFIRM", "BOOKING_OFFER", "Có")),
        ])
    elif screen_consent:
        pickup, dropoff = ("Hồ Hoàn Kiếm", "Nhà hát Lớn") if legacy else ("Hồ Gươm", "Ga Hà Nội")
        interpretations = deque([
            (f"{pickup} đến {dropoff}", {"intent": "BOOK", "pickup": pickup, "dropoff": dropoff}),
            ("đúng vậy", {"action": "CONFIRM"}),
            ("Có", booking_meaning("AFFIRM", "BOOKING_OFFER", "Có")),
        ])
    else:
        interpretations = deque([
            ("Hồ Gươm đến Ga Hà Nội", {"intent": "BOOK", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"}),
            ("đúng vậy", {"action": "CONFIRM"}),
            ("xe máy", booking_meaning(operation="SET", category="MOTORBIKE", vehicle_evidence="xe máy")),
            ("ừ", booking_meaning("AFFIRM", "BOOKING_OFFER", "ừ")),
            ("Khoan, đổi điểm đón sang Tràng Tiền", {
                "pickup": "Tràng Tiền", **booking_meaning(context_edit="đổi điểm đón sang Tràng Tiền"),
            }),
            ("đúng rồi", {"action": "CONFIRM"}),
            ("lấy xe máy", booking_meaning(operation="SET", category="MOTORBIKE", vehicle_evidence="lấy xe máy")),
            ("tôi đồng ý", booking_meaning("AFFIRM", "BOOKING_OFFER", "tôi đồng ý")),
        ])
    audio_transcripts = deque(line[0] for line in interpretations)
    expected_nlu = deque((text, decision) for text, decision in interpretations if decision is not None)
    spoken = []
    synthesized = []
    start_response = _VoiceCall._start_response

    def capture_response(call, reply, *args, **kwargs):
        spoken.append(reply.text)
        return start_response(call, reply, *args, **kwargs)

    monkeypatch.setattr(_VoiceCall, "_start_response", capture_response)

    class Stt:
        async def transcribe(self, _audio):
            return SttResult(audio_transcripts.popleft(), "vi", .3, 1, "double", "double")

    class Tts:
        async def synthesize(self, text):
            synthesized.append(text)
            if scenario == "final-tts-error" and text.startswith("Đã ghi nhận chuyến."):
                raise ServiceError("TTS", "timeout")
            pcm = (1100).to_bytes(2, "little") * (32000 if text.endswith("Bác có muốn đặt chuyến này không?") else 3200)
            data = io.BytesIO()
            with wave.open(data, "wb") as target:
                target.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                target.writeframes(pcm)
            return AudioReply(data.getvalue(), "audio/wav")

    def interpret(text, _context):
        transcript, decision = expected_nlu.popleft()
        assert text == transcript
        return {"evidence": text, **booking_meaning(), **decision}

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.add_middleware(CORSMiddleware, allow_origins=[origin], allow_methods=["*"], allow_headers=["*"])
    app.add_api_websocket_route(PATH, voice_stream)
    app.state.voice_host = VoiceHost(
        GsmVoiceStore(), VoiceBookingGraph(interpret, GsmVoiceBackend(),
                                          verify_booking_consent=lambda _text, _rider: "AUTHORIZE"),
        Stt(), Tts(),
        origins={origin}, auto_barge_in=scenario == "barge-in",
        detector_factory=lambda: SileroStream(online=True, score=lambda pcm: .9 if abs(pcm).max() > .05 else .1),
        opening_prompt=OPENING_PROMPT if happy_path else None,
    )
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = Thread(target=server.run)
    thread.start()
    env = {
        **os.environ, "GSM_TEST_UI_ORIGIN": origin, "GSM_TEST_LOGIN_EMAIL": CUSTOMER, "GSM_TEST_LOGIN_PASSWORD": PASSWORD,
        "VITE_API_BASE_URL": api, "VITE_VOICE_WS_ORIGIN": voice_origin, "VITE_VOICE_TURN_TAKING": "1",
        "VITE_VIETMAP_TILEMAP_KEY": "", "VITE_GSM_WEB_SESSION": "0", "GSM_TEST_VOICE_SCENARIO": scenario,
    }
    try:
        with subprocess.Popen(  # noqa: S603
            ["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"],
            cwd=frontend, env=env, stderr=subprocess.STDOUT, stdout=subprocess.DEVNULL,
        ) as vite:
            try:
                _wait_http(origin, vite)
                result = subprocess.run(  # noqa: S603
                    ["node", "tests/voice/real-peer-check.mjs"], cwd=frontend, env=env,
                    text=True, encoding="utf-8", capture_output=True, check=False, timeout=110,
                )
                assert result.returncode == 0, result.stderr
            finally:
                vite.terminate()
    finally:
        server.should_exit = True
        thread.join(timeout=10)

    assert not audio_transcripts and not expected_nlu
    assert " ".join(synthesized) == " ".join(spoken)
    if happy_path:
        assert maps.modes().count("TWO_WHEELER") == 1
    with connect() as db:
        if route_timeout:
            assert not db.execute("SELECT 1 FROM bookings").fetchone()
            assert db.execute("SELECT 1 FROM quotes WHERE status='READY'").fetchone()
            assert len(spoken) == 3 and "Bác chọn" in spoken[1]
            assert spoken[2].endswith("Bác có muốn đặt chuyến này không?")
            return
        confirmed_bookings = db.execute(
            """SELECT b.booking_code, b.status, q.pickup->>'display_address' AS pickup,
                      q.pickup->>'provider' AS pickup_provider, o.route_metrics->>'provider' AS route_provider
               FROM bookings b JOIN quotes q ON q.id=b.quote_id JOIN quote_options o ON o.id=b.selected_option_id""",
        ).fetchall()
        assert len(confirmed_bookings) == 1
        booking = confirmed_bookings[0]
        assert booking["status"] == "CONFIRMED"
        if happy_path:
            pickup = "Hồ Gươm phía Hàng Khay"
        elif not screen_consent:
            pickup = "Tràng Tiền"
        assert pickup in booking["pickup"]
        assert (booking["pickup_provider"], booking["route_provider"]) == ("VIETMAP", "VIETMAP")
        assert booking["booking_code"] == result.stdout.strip()
        assert spoken[-1] == "Đã ghi nhận chuyến. Mã chuyến đang hiện trên màn hình, bạn có thể kiểm tra và theo dõi chuyến ở đó."
        assert booking["booking_code"] not in spoken[-1]
        cancellations = db.execute(
            "SELECT count(*) AS n FROM call_events WHERE event_type='server.audio.cancelled'",
        ).fetchone()["n"]
        assert cancellations == (2 if scenario == "barge-in" else 0)
        if happy_path or screen_consent:
            confirmations = db.execute(
                """SELECT c.summary_text,c.summary_hash,c.summary_version,c.amount_vnd,q.pickup,q.dropoff
                     FROM confirmation_requests c JOIN quotes q ON q.id=c.quote_id""",
            ).fetchall()
            assert len(confirmations) == 1
            current = confirmations[0]
            if legacy:
                assert current["summary_version"] == 1 and "VND (PROJECT_DEMO)" in current["summary_text"]
                assert current["summary_hash"] == digest({"legacy": current["summary_text"]})
            else:
                assert current["summary_version"] == 3 and "Phương tiện là xe máy" in current["summary_text"]
                assert current["summary_hash"] == digest(current["summary_text"])
            assert all(current["summary_text"] not in text for text in spoken)
            assert all("VND" not in text and "MOTORBIKE" not in text and "PROJECT_DEMO" not in text for text in spoken)
            pickup_label, dropoff_label = spoken_route_labels(
                current["pickup"]["display_address"], current["dropoff"]["display_address"],
            )
            if legacy:
                assert current["summary_text"].count("Hà Nội, 11000, Việt Nam") == 2
                assert (pickup_label, dropoff_label) == (
                    "Hồ Hoàn Kiếm, Phường Hàng Trống, Hà Nội", "Nhà hát Lớn, 1 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội",
                )
                assert f"Đón tại {pickup_label}, đến " + current["dropoff"]["display_address"] in spoken[0]
            dropoff_label = current["dropoff"]["display_address"]
            expected = (f"Bác đi xe máy từ {pickup_label} đến {dropoff_label}, giá thử nghiệm là "
                        f"{spoken_fare_vnd(current['amount_vnd'])}. Bác có muốn đặt chuyến này không?")
            assert spoken[-2] == expected and spoken.count(expected) == 1
            receipts = db.execute(
                """SELECT payload_redacted->>'purpose' AS purpose, payload_redacted->>'summary_hash' AS summary_hash
                    FROM call_events WHERE event_type='internal.presentation.completed'
                    AND payload_redacted->>'channel'='AUDIO' ORDER BY seq""",
            ).fetchall()
            assert [receipt["purpose"] for receipt in receipts] == ["ROUTE", "BOOKING"]
            assert receipts[1]["summary_hash"] == current["summary_hash"]
        if happy_path:
            assert len(spoken) == 5 and spoken[0] == OPENING_PROMPT
            assert "Số 1, Hồ Gươm," in spoken[1] and "Số 2, Hồ Gươm phía Hàng Khay" in spoken[1]
            assert "Đón tại Hồ Gươm phía Hàng Khay" in spoken[2] and "đến Ga Hà Nội" in spoken[2]
        elif screen_consent:
            assert len(spoken) == 4
            fares = db.execute(
                "SELECT fare_vnd, vehicle_category, fare_breakdown->>'service_name' AS service_name FROM quote_options",
            ).fetchall()
            for fare in fares:
                service = spoken_vehicle(fare["vehicle_category"], fare["service_name"])
                label = service[:1].upper() + service[1:]
                assert f"{label} có tổng cước là {spoken_fare_vnd(fare['fare_vnd'])}" in spoken[1]
            if legacy:
                print(f"Synthetic TTS input: {spoken[-2]}")
        else:
            assert any("Đón tại Tràng Tiền" in text for text in spoken)
    assert {kind for kind, *_ in maps} == {"DRIVE", "TWO_WHEELER"}
