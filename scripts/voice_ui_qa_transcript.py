"""Inspect a single final transcript through the voice graph and VietMap in local QA."""

import asyncio
import json
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse

from scripts.voice_ui_qa import is_local_qa_request
from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
from src.agents.voice_booking_graph import VoiceBookingGraph, _bind_tools
from src.gsm import calls, vietmap
from src.gsm.auth import GsmError
from src.gsm.db import connect
from src.gsm.state import row
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.gsm_turns import FinalTurn
from src.services.voice_booking.support import ROOT, setting
from src.services.voice_booking.timing import binding, set_inspector

_probe: ContextVar[dict | None] = ContextVar("transcript_probe", default=None)
_DECISION_FIELDS = ("intent", "action", "pickup", "dropoff")


class LookupStoppedError(Exception):
    """The graph reached an operation outside address lookup."""


def _observe_detail(event, fields):
    probe = _probe.get()
    if probe is None or event.get("call_id") != probe["call_id"]:
        return
    if event["stage"] == "graph.decision_detail":
        probe["decision"] = {key: fields.get(key) for key in _DECISION_FIELDS}
    if event["stage"] == "graph.address_lookup":
        probe["lookups"].append({**fields, "attempts": [], "candidates": None, "place_calls": 0})


def _record_vietmap(get, endpoint, params):
    probe = _probe.get()
    if probe is None or not probe["lookups"] or endpoint not in {"autocomplete", "place"}:
        return get(endpoint, params)
    lookup = probe["lookups"][-1]
    attempt = None
    if endpoint == "autocomplete":
        attempt = {"query": params["text"], "raw_count": None, "labels": []}
        lookup["attempts"].append(attempt)
    else:
        lookup["place_calls"] += 1
    try:
        response = get(endpoint, params)
    except GsmError as error:
        if error.data["code"] != "CANDIDATE_INVALID":
            lookup["provider_error_phase"] = endpoint
        raise
    if attempt is not None and isinstance(response, list):
        attempt["raw_count"] = len(response)
        attempt["labels"] = [
            label[:500] for item in response[:10]
            if isinstance(item, dict) and isinstance(label := item.get("display"), str)
        ]
    return response


@contextmanager
def _capture_candidates(probe):
    lookup = probe["lookups"][-1]
    candidates = []
    try:
        yield candidates
    except GsmError as error:
        lookup["error"] = error.data["code"]
        raise
    lookup["candidates"] = [
        {"label": item["label"], "location": item["address"]["location"]} for item in candidates
    ]


def _lookup_tools(turn, probe):
    tools = _bind_tools(turn)

    def invoke(name, args):
        if name in {"read_call", "set_booking_for"}:
            return tools(name, args)
        if name != "search_address":
            raise LookupStoppedError(name)
        with _capture_candidates(probe) as candidates:
            result = tools(name, args)
            candidates.extend(result["data"]["candidates"])
        return result

    return invoke


class _FareLookup:
    def __init__(self, probe):
        self.probe = probe

    def fare_candidates(self, turn, revision, query):
        with _capture_candidates(self.probe) as candidates:
            candidates.extend(GsmVoiceBackend().fare_candidates(turn, revision, query))
        return candidates

    def fare_estimate(self, *_args):
        raise LookupStoppedError("fare_estimate")


def _run(email, transcript):
    with connect() as db:
        actor = row(db, "SELECT id, role FROM users WHERE email=%s AND role='CUSTOMER' AND status='ACTIVE'",
                    email.strip().lower())
        if actor is None:
            raise LookupStoppedError("qa_customer_missing")
        call = calls.create_call(db, actor, {"voice_mode": "LIVE"})
    turn = FinalTurn(actor["id"], call["call_session_id"], call["audio_epoch"], uuid4(), transcript)
    probe = {
        "call_id": str(turn.call_id), "model_prediction": None, "decision": None,
        "lookups": [], "reply": None, "stopped_at": None,
    }
    token = _probe.set(probe)
    client = None
    try:
        usage = ROOT / (setting("GSM_VOICE_USAGE_DIR") or ".venv")
        client = DeepSeekBookingClient(ledger=usage / "deepseek-nlu-usage.jsonl")
        model = GsmVoiceUnderstanding(client)

        def interpret(text, context):
            try:
                raw = model(text, context)
            except GsmError as error:
                probe["interpretation_error"] = error.data["code"]
                raise
            probe["model_prediction"] = {key: raw.get(key) for key in (*_DECISION_FIELDS, "route_updates")}
            return raw

        graph = VoiceBookingGraph(interpret, _FareLookup(probe), bind_tools=lambda turn: _lookup_tools(turn, probe))
        with binding(call_id=turn.call_id, turn_id=turn.turn_id):
            reply = graph.run(turn)
        probe["reply"] = reply.text if reply else None
    except LookupStoppedError as stop:
        probe["stopped_at"] = str(stop)
    finally:
        _probe.reset(token)
        if client is not None:
            client.close()
        with connect() as db:
            calls.end_call(db, actor, turn.call_id)
    return probe


def mount_transcript_probe(app, port, email):
    """Enable diagnostics in a dedicated process, scoped to each local submission."""
    from scripts.voice_ui_qa_map_judge import run_map_judge

    get = vietmap._get
    vietmap._get = lambda endpoint, params: _record_vietmap(get, endpoint, params)
    set_inspector(None, _observe_detail)
    busy = asyncio.Lock()
    _mount_text_probe(app, port, "/voice-qa/transcript", lambda text: _run(email, text), busy)
    _mount_text_probe(app, port, "/voice-qa/map-judge", run_map_judge, busy)


def _mount_text_probe(app, port, path, run, busy):
    @app.post(path, include_in_schema=False)
    async def inspect_transcript(request: Request):
        if not is_local_qa_request(request, port):
            return JSONResponse({"detail": "Local QA origin required."}, status_code=403)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 24_128:
                return JSONResponse({"detail": "Transcript quá dài."}, status_code=413)
            body.extend(chunk)
        try:
            data = json.loads(body)
            transcript = data.get("transcript") if isinstance(data, dict) else None
            if not isinstance(transcript, str) or len(transcript) > 2000 or not transcript.strip():
                raise ValueError("Invalid transcript length")
            transcript.encode("utf-8")
        except (UnicodeError, ValueError, RecursionError):
            return JSONResponse({"detail": "Nhập transcript từ 1 đến 2.000 ký tự."}, status_code=422)
        if busy.locked():
            return JSONResponse({"detail": "Đang có lượt thử. Vui lòng đợi."}, status_code=429)
        async with busy:
            try:
                return {"data": await asyncio.to_thread(run, transcript)}
            except LookupStoppedError:
                return JSONResponse({"detail": "Tài khoản QA chưa được tạo."}, status_code=503)
            except GsmError as error:
                return JSONResponse({"detail": error.data["code"]}, status_code=502)
