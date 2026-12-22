"""Local QA transcript input for the canonical VoiceHost and booking graph."""

import asyncio
import json
from time import monotonic
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import JSONResponse

from eval.voice.voice_replay import SimulatedTts
from scripts.voice_ui_qa import is_local_qa_request
from src.gsm.auth import GsmError, authenticate
from src.gsm.db import connect
from src.services.voice_booking import host, timing
from src.services.voice_booking.contracts import SttResult

_TTL = 20
_CAP = 16


class StagedTranscript:
    """Consume exactly one operator-entered transcript for the intended QA turn."""

    def __init__(self):
        self.pending = {}

    async def warmup(self):
        return None

    def close(self):
        self.pending.clear()

    def stage(self, call_id, turn_id, text):
        now = monotonic()
        self.pending = {key: value for key, value in self.pending.items() if value[1] > now}
        if call_id in self.pending or len(self.pending) >= _CAP:
            return False
        self.pending[call_id] = (turn_id, now + _TTL, text)
        return True

    def discard(self, call_id, turn_id):
        if (item := self.pending.get(call_id)) and item[0] == turn_id:
            del self.pending[call_id]

    async def transcribe(self, _audio):
        call_id, turn_id, _ = timing._IDENTIFIERS.get()
        text = ""
        if (item := self.pending.get(call_id)) and item[0] == turn_id:
            del self.pending[call_id]
            if monotonic() < item[1]:
                text = item[2]
        return SttResult(text, "vi-VN", 0, 0, "qa", "transcript")


def _actor_id(authorization):
    with connect() as db:
        return authenticate(db, authorization)["id"]


def mount_full_transcript(app, port, detector):
    """Use the MVP graph with silent audio I/O in the isolated QA app."""
    stt = StagedTranscript()
    base_factory = host.configured_host

    def configure(settings):
        voice = base_factory(settings)
        voice.stt.close()
        voice.tts.close()
        voice.stt, voice.tts = stt, SimulatedTts()
        voice.detector_factory = detector
        return voice

    host.configured_host = configure

    @app.post("/voice-qa/stage-transcript", include_in_schema=False)
    async def stage_transcript(request: Request):
        if not is_local_qa_request(request, port):
            return JSONResponse({"detail": "Local QA origin required."}, status_code=403)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 24_300:
                return JSONResponse({"detail": "Transcript quá dài."}, status_code=413)
            body.extend(chunk)
        try:
            data = json.loads(body)
            call_id = UUID(data["call_session_id"])
            text = data["transcript"]
            if not isinstance(text, str) or not text.strip() or len(text) > 2000:
                raise ValueError("Invalid transcript")
            text.encode("utf-8")
        except (KeyError, ValueError, AttributeError, TypeError, RecursionError):
            return JSONResponse({"detail": "Nhập transcript từ 1 đến 2.000 ký tự."}, status_code=422)
        try:
            actor = await asyncio.to_thread(_actor_id, request.headers.get("authorization", ""))
        except GsmError as error:
            return JSONResponse({"detail": error.data["code"]}, status_code=401)
        voice_host = request.app.state.voice_host
        call = voice_host.calls.get(call_id) if voice_host is not None else None
        if call is None or call.closed or call.ticket.actor_id != actor or call.status != "ACTIVE":
            return JSONResponse({"detail": "Phiên thoại QA không còn hoạt động."}, status_code=409)
        turn_id = uuid4()
        if not stt.stage(call_id, turn_id, text):
            return JSONResponse({"detail": "Đang chờ nhận lượt trước. Thử lại sau."}, status_code=429)
        asyncio.get_running_loop().call_later(_TTL, stt.discard, call_id, turn_id)
        return {"data": {"turn_id": str(turn_id)}}
