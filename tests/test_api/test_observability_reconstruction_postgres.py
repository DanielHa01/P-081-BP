"""A multi-turn synthetic session on the real VoiceHost, graph, tools and Postgres, rebuilt from telemetry alone.

Providers are deterministic fakes at their HTTP/audio boundary (DeepSeek Responses session, STT, TTS, maps); the
product code, WebSocket protocol, ACK/consent logic and the database are real. Needs GSM_TEST_DATABASE_URL.
"""

import base64
import hmac
import io
import json
import time
import wave
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID, uuid4

import anyio
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from scripts.qa_reconstruct_session import load, reconstruct
from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
from src.agents.voice_booking_graph import VoiceBookingGraph
from src.config import get_settings
from src.gsm.db import connect
from src.observability import runtime as observability
from src.observability import semantic
from src.services.voice_booking.audio import SileroStream
from src.services.voice_booking.contracts import AudioReply, SttResult
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.host import OPENING_PROMPT, PATH, GsmVoiceStore, VoiceHost
from tests.test_api.test_gsm_maps_postgres import maps as maps_fixture
from tests.test_api.test_gsm_postgres import CUSTOMER, create_call, login, post
from tests.test_api.test_gsm_postgres import client as postgres_client
from tests.test_api.test_gsm_voice_understanding import _turn_output
from tests.test_api.test_voice_booking_graph import booking_meaning

client = postgres_client
maps = maps_fixture
ORIGIN = "http://127.0.0.1:5173"
PCM = base64.b64encode(bytes(640)).decode()
SECRET = "qa-reconstruction-secret-0123456789"
KEY = hmac.digest(SECRET.encode(), b"gsm08:observability-reference:v1", "sha256")


def marker_for(call_id):
    stamp = str(int(time.time()))
    return f"{stamp}.{hmac.digest(KEY, b'synthetic:' + UUID(call_id).bytes + stamp.encode(), 'sha256').hex()}"


def drain(chan):
    assert chan.sink.flush(10), 'the writer did not finish in time'


@pytest.mark.parametrize("authorized", [True, False])
def test_session_is_reconstructable_from_semantic_telemetry_and_silent_without_a_grant(
        client, maps, monkeypatch, tmp_path, authorized):
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

    exported = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            exported.append(ExportTraceServiceRequest.FromString(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    Thread(target=server.serve_forever, daemon=True).start()
    for name in ("operational", "diagnostic"):
        (tmp_path / f"{name}.jsonl").touch()
    monkeypatch.setenv("GSM_RELEASE_SHA", "b" * 40)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-private-key-0123456789abcdef")
    obs = SimpleNamespace(
        gsm_obs_enabled=True, gsm_obs_sampling_rate=.1, gsm_obs_qa_full_sample=True, gsm_obs_environment="qa",
        gsm_obs_otlp_endpoint=f"http://127.0.0.1:{server.server_port}/v1/traces", app_env="test",
        gsm_jwt_secret=SecretStr(SECRET), gsm_obs_spool_directory=str(tmp_path),
        gsm_obs_semantic_debug=True, gsm_obs_gcp_project="")

    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "VOICE_FIRST")
    monkeypatch.setattr(settings, "gsm_voice_ws_url", "ws://127.0.0.1:58082/api/v1/voice-stream")
    auth = login(client, CUSTOMER)
    call_id = create_call(client, auth, "LIVE")
    ticket = post(client, f"/calls/{call_id}/stream-tickets", auth).json()["data"]["ticket"]

    first = "Hồ Gươm đến Ga Hà Nội"
    lines = deque([first, "đúng rồi", "ờ cái đó", "xe máy", "ừ", "vâng"])
    decisions = {
        first: {"intent": "BOOK", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"},
        "đúng rồi": {"action": "CONFIRM"},
        "ờ cái đó": {"intent": "OTHER", "action": "UNCLEAR"},
        "xe máy": booking_meaning(operation="SET", category="MOTORBIKE", vehicle_evidence="xe máy"),
        "ừ": booking_meaning("AFFIRM", "BOOKING_OFFER", "ừ"),
        "vâng": booking_meaning("AFFIRM", "BOOKING_OFFER", "vâng"),
    }
    spoken = []

    def provider(_url, **kwargs):
        """The DeepSeek Responses endpoint, answered deterministically from the request it received."""
        name = kwargs["json"]["text"]["format"]["name"]
        messages = kwargs["json"]["input"]
        try:
            utterance = json.loads(messages[-1]["content"]).get("utterance", "")
        except (ValueError, AttributeError):
            utterance = ""
        decision = decisions.get(utterance, {})
        result = ({"decision": "AUTHORIZE"} if name == "gsm_booking_consent_verification" else
                  _turn_output(decision.get("intent", "CONTINUE"), decision.get("action", "CONTINUE"), utterance))
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "status": "completed", "usage": {"input_tokens": 200, "output_tokens": 40,
                                             "input_tokens_details": {"cached_tokens": 128}},
            "output": [{"type": "message", "role": "assistant",
                        "content": [{"type": "output_text", "text": json.dumps(result)}]}]}
        return response

    session = Mock()
    session.post.side_effect = provider
    llm = DeepSeekBookingClient(session=session, ledger=tmp_path / "ledger.jsonl")
    understand = GsmVoiceUnderstanding(llm)

    def interpret(text, context):
        understand(text, context)          # the real prompt, masking, transport and parse; the fixture decision drives the graph
        return {"evidence": text, **booking_meaning(), **decisions[text]}

    class Stt:
        async def transcribe(self, audio):
            return SttResult(lines.popleft(), "vi", .16, 1, "double", "double")

    class Tts:
        async def synthesize(self, text):
            spoken.append(text)
            data = io.BytesIO()
            with wave.open(data, "wb") as target:
                target.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                target.writeframes(bytes(640))
            return AudioReply(data.getvalue(), "audio/wav")

    backend = GsmVoiceBackend()
    graph = VoiceBookingGraph(interpret, backend, verify_booking_consent=understand.verify_booking_consent)
    host = VoiceHost(GsmVoiceStore(), graph, Stt(), Tts(), origins={ORIGIN}, auto_barge_in=True,
                     detector_factory=lambda: SileroStream(online=True, score=lambda _: .8), opening_prompt=OPENING_PROMPT)
    app = FastAPI()
    app.add_api_websocket_route(PATH, host.handle)

    def send(socket, kind, **payload):
        socket.send_json({"version": "1.0", "type": f"client.{kind}", "event_id": str(uuid4()),
                          "call_session_id": call_id, "payload": payload})

    def read(socket, kind):
        async def receive():
            with anyio.fail_after(8):
                for _ in range(32):
                    message = await socket._send_rx.receive()
                    assert message["type"] == "websocket.send", message.get("code")
                    event = json.loads(message["text"])
                    assert event["type"] != "server.error", event["payload"]
                    if event["type"] == f"server.{kind}":
                        return event["payload"]
            pytest.fail(f"Expected server.{kind}")
        try:
            return socket.portal.call(receive)
        except TimeoutError:
            pytest.fail(f"Timed out waiting for server.{kind}", pytrace=False)

    def utterance(socket):
        turn = str(uuid4())
        send(socket, "audio.start", turn_id=turn)
        for index in range(8):
            send(socket, "audio.append", turn_id=turn, chunk_index=index, pcm_s16le_base64=PCM)
        send(socket, "audio.commit", turn_id=turn, last_chunk_index=7)
        read(socket, "transcript.final")
        return read(socket, "response.finished")

    headers = {"Origin": ORIGIN, **({"x-gsm-synthetic-marker": marker_for(call_id)} if authorized else {})}
    try:
        with observability.lifespan(obs):
            chan = semantic.channel()
            assert chan is not None
            with TestClient(app) as ws_client, ws_client.websocket_connect(PATH, headers=headers) as socket:
                send(socket, "session.start", ticket=ticket, resume_after_seq=0)
                read(socket, "session.ready")
                send(socket, "playback.finished", **read(socket, "response.finished"))
                for _ in range(3):                      # route, quote, vehicle question
                    send(socket, "playback.finished", **utterance(socket))
                stale = utterance(socket)
                interruption = {key: stale[key] for key in ("response_id", "audio_epoch")}
                send(socket, "interrupt", **interruption)
                assert read(socket, "audio.cancelled")["audio_epoch"] == 1
                send(socket, "playback.finished", **stale)
                send(socket, "playback.finished", **utterance(socket))      # offer read back
                send(socket, "playback.finished", **utterance(socket))      # consent -> booking
                read(socket, "state.updated")
            drain(chan)
            stats = chan.stats()
        time.sleep(.5)
    finally:
        server.shutdown()
        server.server_close()
    with connect() as db:
        bookings = db.execute("SELECT booking_code, status FROM bookings WHERE call_session_id=%s", (call_id,)).fetchall()
    assert len(bookings) == 1 and bookings[0]["status"] == "CONFIRMED"      # product outcome identical either way
    path = Path(tmp_path / "semantic.jsonl")

    if not authorized:
        assert path.read_text(encoding="utf-8") == ""                       # no grant, no content, no records
        assert stats["emitted"] == 0
        return

    records = load([path])
    assert records and stats["spool_dropped"] == 0 and stats["dropped_error"] == 0
    blob = path.read_text(encoding="utf-8")
    for private in (SECRET, ticket, "sk-test-private-key", "Authorization", "x-gsm-synthetic-marker"):
        assert private not in blob
    report = reconstruct(records, call_id)
    turns = [t for t in report["turns"] if t["customer_said"] != "missing"]

    # 1 + 2: what the customer said and the STT result, in order
    said = [t["customer_said"][0] for t in turns]
    assert said == ["Hồ Gươm đến Ga Hà Nội", "đúng rồi", "ờ cái đó", "xe máy", "ừ", "vâng"]
    # 3: LLM input/output, raw before parse, parsed, tokens, latency, per attempt
    for turn, line in zip(turns, said, strict=True):
        attempt = next(a for a in turn["llm"] if a["call"]["operation"] == "interpret")
        assert any(line in m["content"] for m in attempt["messages"] if m["role"] == "user")
        assert json.loads(attempt["raw_response"])["utterance_evidence"] == line
        assert attempt["parse"][0]["ok"] and attempt["parse"][0]["parsed"]["utterance_evidence"] == line
        assert attempt["call"]["input_tokens"] == 200 and attempt["call"]["cached_input_tokens"] == 128
        assert attempt["call"]["latency_ms"] >= 0 and attempt["raw_state"] == "complete"
    # 4 + 5: every node's input and output, plus the state change they caused
    for turn in turns:
        names = [n["node"] for n in turn["nodes"]]
        assert names[:2] == ["read_call", "interpret"] and names[-1] in {"booking", "history", "handoff"}
        assert all(n["input"] != "missing" and n["outcome"] == "ok" for n in turn["nodes"])
    assert any(n["state_diff"] for t in turns for n in t["nodes"])
    # 6: tool calls with arguments and results
    tools = {c["name"]: c for t in turns for c in (t["tool_calls"] if t["tool_calls"] != "none" else [])}
    assert {"read_call", "search_address", "quote_ride", "prepare_summary"} <= set(tools)
    searches = [c["arguments"] for t in turns for c in (t["tool_calls"] if t["tool_calls"] != "none" else [])
                if c["name"] == "search_address"]
    assert {(a["slot"], a["query"]) for a in searches} == {("PICKUP", "Hồ Gươm"), ("DROPOFF", "Ga Hà Nội")}
    assert tools["quote_ride"]["result"] and "error_class" not in {k for k, v in tools["quote_ride"].items() if v}
    # 7: why the graph took the next action
    assert all(t["why_next"] != "missing" for t in turns[:2])
    assert any("decision_detail" in json.dumps(t["why_next"]) or t["why_next"] for t in turns)
    # 8: what the agent said, exactly as sent to TTS
    agent = [text for t in turns for text in t["agent_said"] if t["agent_said"] != "missing"]
    assert [s for s in spoken[1:] if s] and all(any(semantic.scrub_text(s) in a for a in agent) for s in spoken[1:])
    # 9: playback and consent evidence, then 10: the booking
    transitions = [b for t in turns for b in (t["booking"] if t["booking"] != "none" else [])]
    actions = [(b["entity"], b["action"], b["outcome"]) for b in transitions]
    assert ("presentation", "present", "ok") in actions and ("booking", "confirm", "ok") in actions
    assert ("route", "confirm", "ok") in actions and ("confirmation", "read", "ok") in actions
    confirm = next(b for b in transitions if (b["entity"], b["action"]) == ("booking", "confirm"))
    assert semantic.scrub_text(bookings[0]["booking_code"]) in json.dumps(confirm["data"], ensure_ascii=False)
    assert actions.index(("presentation", "present", "ok")) < actions.index(("booking", "confirm", "ok"))
    # correlation: log records join the exported spans of the same turn
    spans = [(span.name, span.trace_id.hex(), span.span_id.hex()) for message in exported
             for resource in message.resource_spans for scope in resource.scope_spans for span in scope.spans]
    turn_traces = {trace for name, trace, _ in spans if name == "voice.turn"}
    assert len(turn_traces) >= 6
    for turn in turns:
        assert turn["trace_id"] in turn_traces
    span_ids = {sid for _, _, sid in spans}
    assert all(r["span_id"] in span_ids for r in records if r.get("span_id") and r.get("trace_id") in turn_traces)
    assert {r["call_id"] for r in records} == {call_id} and all(r["traffic"] == "synthetic" for r in records)
    assert [r["seq"] for r in records] == sorted(r["seq"] for r in records)
    (tmp_path / "reconstructed.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
