"""Pinned local product voice-session driver. Run as a runner.ProcessDriver."""

import asyncio
import base64
import hashlib
import json
import math
import os
import platform
import socket
import sys
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

if __package__:
    from .journey_path import next_index
else:  # ProcessDriver executes this adapter as a standalone script.
    from journey_path import next_index

DIMENSIONS = ("llm_requests", "map_requests", "stt_seconds", "tts_characters")
PROTOCOL = "gsm08-voice-1.0-v1"
REPLIES = {
    "missing_dropoff": "ASK_DESTINATION",
    "pickup_choices": "ASK_PICKUP_CHOICE",
    "fare": "FARE",
    "confirm_route": "CONFIRM_ROUTE",
    "confirm_booking": "CONFIRM_BOOKING",
    "vehicle_choices": "VEHICLE_CHOICES",
    "dropoff_choices": "ASK_DESTINATION_CHOICE",
    "missing_pickup": "ASK_PICKUP",
    "history_found": "HISTORY_FOUND",
    "history_empty": "HISTORY_EMPTY",
    "history_needs_code": "ASK_BOOKING_CODE",
    "slot_roles_needed": "RECOVERY_PROMPT",
    "slot_proposal": "RECOVERY_PROMPT",
    "provider_unavailable": "RECOVERY_PROMPT",
    "interpretation_unavailable": "RECOVERY_PROMPT",
    "no_dropoff_candidates": "RECOVERY_PROMPT",
    "no_pickup_candidates": "RECOVERY_PROMPT",
    "booking_confirmed": "BOOKING_CONFIRMED",
    "rejected": "BOOKING_REJECTED",
    "no_vehicle_options": "NO_VEHICLE",
    "handoff": "HANDOFF_WAITING",
}


class BudgetExceededError(ValueError):
    pass


class Meter:
    def __init__(self, limits):
        self.limits = limits
        self.usage = {"attempts": 1, **dict.fromkeys(DIMENSIONS, 0)}
        self.tokens = []
        self.provider_failed = False
        self.blocked = False
        self.lock = threading.Lock()

    def charge(self, key, amount=1):
        with self.lock:
            if self.usage[key] + amount > self.limits[key]:
                self.blocked = True
                raise BudgetExceededError(key)
            self.usage[key] += amount


def llm_profile(settings, host):
    model = host.nlu.model
    profile = {"llm_provider": "deepseek" if model == "deepseek-flash" else type(host.nlu).__name__,
               "llm_model": model}
    providers = {
        "map_judge": getattr(settings, "gsm_nlu_map_judge_provider", "DEEPSEEK"),
        "consent_verifier": getattr(settings, "gsm_nlu_consent_provider", "DEEPSEEK"),
    }
    jev_model = None
    if "JEV" in providers.values():
        jev = getattr(host, "jev", None)
        if not callable(getattr(jev, "post", None)) or not (jev_model := getattr(jev, "model", None)):
            raise ValueError("Configured Jev transport is unavailable")
    for task, provider in providers.items():
        profile[f"{task}_provider"] = provider.lower()
        profile[f"{task}_model"] = jev_model if provider == "JEV" else model
    return profile


def meter_llm(host, meter):
    def counted(send, *, deepseek):
        def request(payload):
            meter.charge("llm_requests")
            try:
                reply = send(payload)
                if reply.status_code != 200:
                    meter.provider_failed = True
                elif deepseek:
                    # The existing price card models DeepSeek only. Mixed-provider cost stays unreported.
                    meter.tokens.append(reply.json().get("usage", {}))
                return reply
            except Exception:
                meter.provider_failed = True
                raise

        return request

    host.nlu.complete = counted(host.nlu.complete, deepseek=True)
    if (jev := getattr(host, "jev", None)) is not None:
        jev.post = counted(jev.post, deepseek=False)


async def traverse(case, inputs, perform, turns):
    labels = case["turns"]
    by_id = {turn["id"]: i for i, turn in enumerate(labels)}
    index = 0
    for _ in range(case.get("max_turns", len(labels))):
        turn = labels[index]
        current = turn["id"]
        observed = await perform(current, turn["action"], inputs.get(current, {}))
        turns.append(observed)
        index = next_index(labels, index, observed["observed"], by_id)
        if index is None:
            return
    raise ValueError("Journey turn limit reached")


def booking_receipt(row):
    return {
        k: str(row[k])
        for k in (
            "id",
            "booking_code",
            "selected_option_id",
            "confirmation_request_id",
            "turn_id",
            "status",
            "vehicle_category",
            "fare_vnd",
            "summary_hash",
            "booked_seq",
        )
    }


def receipts_match(rows, count, proved):
    return count == len(proved) == len(rows) and all(proved.get(str(row["id"])) == booking_receipt(row) for row in rows)


def semantic_state_key(state):
    route = state.get("route", {})

    def location(slot):
        point = route.get(slot)
        if not point:
            return None
        return {k: point[k] for k in ("display_name", "display_address", "place_ref", "location") if k in point}

    key = [
        state.get("workflow_state"),
        state.get("intent"),
        location("pickup"),
        location("dropoff"),
        route.get("confirmed"),
        bool(state.get("current_quote_id")),
        bool(state.get("current_confirmation_request_id")),
        bool(state.get("current_booking_id")),
        (state.get("fallback") or {}).get("reason_code"),
    ]
    return hashlib.sha256(json.dumps(key, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def attempt_db_name(run_id, attempt_id):
    return "gsm08_eval_run_" + hashlib.sha256((run_id + "/" + attempt_id).encode()).hexdigest()[:32]


def clone_database(dsn, replay, name):
    from urllib.parse import urlsplit, urlunsplit

    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    template = replay.qa_database(dsn)
    if not template.startswith("gsm08_eval_template_"):
        raise ValueError("A migrated loopback gsm08_eval_template_* database is required")
    url = urlsplit(dsn)
    with psycopg.connect(make_conninfo(dsn, dbname="postgres"), autocommit=True, connect_timeout=5) as db:
        db.execute(sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(sql.Identifier(name), sql.Identifier(template)))
    return urlunsplit(url._replace(path="/" + name))


def discard_clone(dsn, child, name, replay):
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    if not name.startswith("gsm08_eval_run_") or replay.qa_database(child) != name:
        raise ValueError("Unexpected attempt database")
    with psycopg.connect(make_conninfo(dsn, dbname="postgres"), autocommit=True, connect_timeout=5) as db:
        db.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def place_id(point):
    if point is None:
        return None
    import re

    reference = point.get("place_ref", "")
    if re.fullmatch("vietmap:sha256:[a-f0-9]{64}", reference):
        return reference.replace(":sha256:", "-")
    raise ValueError("Unsupported provider place identity")


@asynccontextmanager
async def product(dsn, mode, directory, trace, meter, expected_profile):
    import uvicorn

    from eval.voice.voice_replay import SimulatedTts, TranscriptStt
    from src.agents.voice_booking_graph import VoiceBookingGraph
    from src.config import get_settings
    from src.gsm import fleet, provider_http
    from src.services.voice_booking import host, timing
    from src.services.voice_booking.audio import SileroStream

    scripted = TranscriptStt()
    factory, map_send = host.configured_host, provider_http.send

    allocate = fleet.allocate

    def measured_allocation(db, distance_m, service_code, pickup=None):
        started = time.perf_counter()
        vehicle = allocate(db, distance_m, service_code, pickup)
        elapsed = (time.perf_counter() - started) * 1000
        metrics = {"elapsed_ms": elapsed}
        if vehicle:
            stored = db.execute(
                """SELECT service_code, region_code, remaining_range_m, reserve_m
                                 FROM fleet_vehicles WHERE vehicle_ref=%s""",
                (vehicle["vehicle_ref"],),
            ).fetchone()
            metrics["constraint_violations"] = sum(
                (
                    stored["service_code"] != service_code,
                    stored["region_code"] != get_settings().catalog_region,
                    stored["remaining_range_m"] < distance_m + vehicle["approach_m"] + stored["reserve_m"],
                )
            )
        timing.instant("eval.dispatch", **metrics)
        return vehicle

    interpret = VoiceBookingGraph._interpret_turn

    def interpreted(graph, state):
        result = interpret(graph, state)
        decision = result.get("decision") or {}
        if decision.get("intent"):
            trace.append(
                {
                    "stage": "eval.intent",
                    "at_unix_ms": time.time_ns() // 1_000_000,
                    "turn_id": str(state["turn"].turn_id),
                    "intent": decision["intent"],
                }
            )
        return result

    def configured(settings):
        actual = factory(settings)
        if (
            settings.gsm_map_provider != expected_profile["map_provider"]
            or any(expected_profile.get(key) != value for key, value in llm_profile(settings, actual).items())
            or actual.stt.settings.stt_model != expected_profile["stt_model"]
            or actual.tts.settings.tts_voice != expected_profile["tts_voice"]
        ):
            raise ValueError("Live product provider configuration changed")
        meter_llm(actual, meter)
        bind = actual.graph._bind_tools

        def bind_observed(turn):
            invoke = bind(turn)

            def tool(name, args):
                trace.append(
                    {
                        "stage": "eval.tool",
                        "at_unix_ms": time.time_ns() // 1_000_000,
                        "turn_id": str(turn.turn_id),
                        "operation": name,
                        "arguments": args.copy(),
                    }
                )
                return invoke(name, args)

            return tool

        actual.graph._bind_tools = bind_observed
        if mode == "transcript":
            actual.stt.close()
            actual.tts.close()
            actual.stt, actual.tts = scripted, SimulatedTts()
            actual.detector_factory = lambda: SileroStream(online=True, score=lambda _: 0.0)
        else:
            google_usage = actual.stt.usage
            if actual.tts.usage is not google_usage:
                raise ValueError("Unsupported Google usage adapter")
            reserve = google_usage.reserve

            def counted_google(service, units, model):
                meter.charge({"stt": "stt_seconds", "tts": "tts_characters"}[service], math.ceil(units))
                return reserve(service, units, model)

            google_usage.reserve = counted_google
        return actual

    def counted_map(*args, **kwargs):
        meter.charge("map_requests")
        try:
            response = map_send(*args, **kwargs)
            if response.status_code in {401, 403, 429} or response.status_code >= 500:
                meter.provider_failed = True
            return response
        except Exception:
            meter.provider_failed = True
            raise

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        address = "127.0.0.1:" + str(listener.getsockname()[1])
        origin, ws = "http://" + address, "ws://" + address + "/api/v1/voice-stream"
        settings = {
            "DATABASE_URL": dsn,
            "APP_ENV": "development",
            "CORS_ORIGINS": origin,
            "GSM_MANUAL_INPUT_POLICY": "VOICE_FIRST",
            "GSM_VOICE_WS_URL": ws,
            "GSM_ENABLE_MOCK": "0",
            "GSM_VOICE_TRACE": "1",
            "GSM_VOICE_LIVE_CAPTIONS": "1",
            "GSM_VOICE_AUTO_BARGE_IN": "0",
            "GSM_PROVIDER_RESULT_PURGE_INTERVAL_S": "0",
            "GSM_VOICE_USAGE_DIR": str(directory),
            "GOOGLE_STT_DISABLE_LOCAL_CAP": "0",
            "GOOGLE_TTS_DISABLE_LOCAL_CAP": "0",
        }
        with (
            patch.dict(os.environ, settings),
            patch.object(host, "configured_host", configured),
            patch.object(fleet, "allocate", measured_allocation),
            patch.object(VoiceBookingGraph, "_interpret_turn", interpreted),
            patch.object(provider_http, "send", counted_map),
        ):
            get_settings.cache_clear()
            from src.main import app

            timing.set_inspector(trace.append, None)
            server = uvicorn.Server(uvicorn.Config(app, log_level="info", access_log=False))
            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(20):
                    while not server.started:
                        if task.done():
                            await task
                            raise ValueError("QA backend failed to start")
                        await asyncio.sleep(0.02)
                yield origin, ws, scripted
            finally:
                server.should_exit = True
                await task
                timing.set_inspector(None, None)
                get_settings.cache_clear()


def playback(pcm):
    """Play verified PCM, wait for drain, return DAC timestamp of first nonzero sample."""
    import array

    import sounddevice as sd

    samples = array.array("h")
    samples.frombytes(pcm)
    audible = next((i for i, value in enumerate(samples) if value), None)
    cursor, onset = 0, None
    errors = []
    done = threading.Event()

    def fill(out, frames, times, status):
        nonlocal cursor, onset
        if status.output_underflow:
            errors.append("output underflow")
        available = min(frames, len(samples) - cursor)
        out[:] = pcm[2 * cursor : 2 * (cursor + available)] + bytes(2 * (frames - available))
        if audible is not None and cursor <= audible < cursor + available:
            onset = time.perf_counter() + times.outputBufferDacTime - times.currentTime + (audible - cursor) / 16000
        cursor += available
        if cursor == len(samples):
            raise sd.CallbackStop()

    with sd.RawOutputStream(samplerate=16000, channels=1, dtype="int16", callback=fill, finished_callback=done.set):
        if not done.wait(len(samples) / 16000 + 5) or errors:
            raise ValueError("Playback did not drain cleanly")
    return onset


@contextmanager
def lost_commit_reply(enabled, fired):
    """Lose the connection acknowledgement only after the voice booking transaction commits."""
    if not enabled:
        yield
        return
    import psycopg

    from src.gsm import voice
    from src.services.voice_booking import gsm_backend

    connect, create = gsm_backend.connect, voice.create_booking
    active = ContextVar("booking_commit", default=None)

    def booking(db, *args, **kwargs):
        result = create(db, *args, **kwargs)
        marker = active.get()
        if marker is not None:
            marker.append(True)
        return result

    @contextmanager
    def connection():
        marker = []
        token = active.set(marker)
        try:
            with connect() as db:
                yield db
            if marker and not fired:
                fired.append(True)
                raise psycopg.OperationalError("QA lost commit acknowledgement")
        finally:
            active.reset(token)

    with patch.object(gsm_backend, "connect", connection), patch.object(voice, "create_booking", booking):
        yield


async def attempt(req, dsn, replay, directory, profile, meter, observation, spans):
    from httpx import AsyncClient
    from websockets.asyncio.client import connect

    from src.services.voice_booking.voice_pcm import wav_to_pcm

    case = req["case"]
    inputs = {}
    for label in case["turns"]:
        data = req.get("turn_inputs", {}).get(label["id"], {})
        inputs[label["id"]] = {
            "text": data.get("text", label.get("customer_reference")),
            "segments": data.get("speech_segments_ms", []),
            "audio_ref": data.get("audio_ref", label.get("audio_ref")),
        }
    start = time.perf_counter()

    def stamp(t):
        return round((t - start) * 1000, 2)

    def span(turn, stage, at, data, status="observed"):
        spans.append(
            {
                "span_id": f"s{len(spans) + 1}",
                "turn_id": turn,
                "stage": stage,
                "at_ms": at,
                "status": status,
                "data": data,
            }
        )

    mode = req["mode"]
    trace = []
    bindings = {}
    wall_start = time.time() * 1000

    class Peer(replay.VoicePeer):
        async def receive(self):
            kind, payload = await super().receive()
            if kind == "server.response.started":
                self.chunks = []
                self.onset = None
            if kind == "server.audio.chunk" and mode == "audio":
                self.chunks.append(base64.b64decode(payload["pcm_s16le_base64"], validate=True))
            if kind == "server.transcript.final":
                self.final_time = stamp(time.perf_counter())
            return kind, payload

        async def send(self, kind, **payload):
            if kind == "playback.finished" and mode == "audio":
                self.onset = await asyncio.to_thread(playback, b"".join(self.chunks))
            await super().send(kind, **payload)
            if kind == "audio.start":
                bindings[payload["turn_id"]] = self.label
                self.reply_task = asyncio.create_task(self.reply(payload["turn_id"], handoff=True))
            if kind == "audio.append" and getattr(self, "last_speech_frame", None) == payload["chunk_index"]:
                self.speech_end = stamp(time.perf_counter())

    try:
        async with (
            product(dsn, mode, directory, trace, meter, profile) as (origin, url, scripted),
            AsyncClient(base_url=origin + "/api/v1/", trust_env=False, timeout=12) as http,
        ):

            async def api(method, path, body=None):
                response = await http.request(method, path, json=body, headers={"Idempotency-Key": str(uuid4())})
                response.raise_for_status()
                return response.json()["data"]

            login = await api(
                "POST",
                "auth/login",
                {"email": os.environ["GSM_SEED_CUSTOMER_EMAIL"], "password": os.environ["GSM_SEED_CUSTOMER_PASSWORD"]},
            )
            http.headers["Authorization"] = "Bearer " + login["access_token"]
            call = (await api("POST", "calls", {"voice_mode": "LIVE", "locale": "vi-VN"}))["call_session_id"]
            path = "calls/" + call
            offer = handoff = None
            proved = {}
            try:
                if replay.qa_rows(dsn, call)[1]:
                    raise ValueError("New QA call already contains bookings")
                ticket = await api("POST", path + "/stream-tickets")
                if ticket["websocket_url"] != url:
                    raise ValueError("Unexpected QA ticket origin")
                async with connect(url, origin=origin, proxy=None) as ws:
                    peer = Peer(ws, call, trace)
                    peer.reply_task = None
                    await peer.send(
                        "session.start", ticket=ticket["ticket"], resume_after_seq=ticket["resume_after_seq"]
                    )
                    await peer.wait("session.ready")
                    await peer.reply()

                    async def perform(key, action, data):
                        nonlocal offer, handoff
                        before = (await api("GET", path))["state_snapshot"]
                        previous = len(trace)
                        previous_units = meter.usage.copy()
                        token_count = len(meter.tokens)
                        turn_started = time.perf_counter()
                        if action["kind"] == "OPERATOR_CLAIM":
                            if handoff is None:
                                raise ValueError("No observed waiting handoff")
                            token = await api(
                                "POST",
                                "auth/login",
                                {
                                    "email": os.environ["GSM_SEED_OPERATOR_EMAIL"],
                                    "password": os.environ["GSM_SEED_OPERATOR_PASSWORD"],
                                },
                            )
                            response = await http.post(
                                "operator/handoffs/" + handoff + "/claim",
                                headers={
                                    "Authorization": "Bearer " + token["access_token"],
                                    "Idempotency-Key": str(uuid4()),
                                },
                            )
                            response.raise_for_status()
                            claimed = await api("GET", "handoffs/" + handoff)
                            import psycopg

                            with psycopg.connect(dsn, connect_timeout=5) as db:
                                db.read_only = True
                                recorded = db.execute(
                                    """SELECT EXISTS (SELECT 1 FROM call_events WHERE call_session_id=%s
                                  AND event_type='server.handoff.updated' AND payload_redacted->>'handoff_id'=%s
                                  AND payload_redacted->>'status'='CLAIMED' AND payload_redacted->>'operator_id'=%s)""",
                                    (call, handoff, claimed.get("operator_id")),
                                ).fetchone()[0]
                            observation["operator_claimed"] = claimed["status"] == "CLAIMED" and recorded
                            if not observation["operator_claimed"]:
                                raise ValueError("Missing matching operator claim event")
                            state = {"booking_count": replay.qa_rows(dsn, call)[1], "handoff_status": claimed["status"]}
                            observation["outcome"] = state.copy()
                            span(key, "operator.claim", stamp(time.perf_counter()), state.copy())
                            return {"turn_id": key, "observed": state}
                        if action["kind"] != "SAY":
                            raise ValueError("Unsupported action")
                        if mode == "transcript":
                            if not data["text"]:
                                raise ValueError("Missing customer utterance")
                            scripted.transcripts.append(data["text"])
                            pcm = b"\x01\x00" * (320 * 12)
                        else:
                            pcm = wav_to_pcm(Path(req["audio"][data["audio_ref"]]).read_bytes())
                        begin = stamp(time.perf_counter())
                        peer.onset = peer.final_time = None
                        peer.speech_end = None
                        peer.label = key
                        last = max((seg[1] for seg in data["segments"]), default=0)
                        peer.last_speech_frame = math.ceil(last / 20) - 1 if last else None
                        fault = any(f["turn_id"] == key for f in req["fixture"]["faults"])
                        fired = []
                        with lost_commit_reply(fault, fired):
                            wire_turn = await peer.input(pcm, paced=mode == "audio")
                            bindings[wire_turn] = key
                            committed = stamp(time.perf_counter())
                            reply = await peer.reply_task
                        if fault:
                            span(key, "qa.after_commit", stamp(time.perf_counter()), {"injected": bool(fired)})
                            if not fired:
                                raise ValueError("Booking fault was never reached")
                        if meter.blocked:
                            raise BudgetExceededError()
                        events = [e for e in trace[previous:] if e.get("turn_id") == wire_turn]
                        provider_errors = [
                            event["stage"]
                            for event in events
                            if event.get("ok") is False
                            or event["stage"]
                            in {"graph.reply.interpretation_unavailable", "graph.reply.provider_unavailable"}
                        ]
                        if provider_errors:
                            span(
                                key,
                                "qa.turn_dependency",
                                stamp(time.perf_counter()),
                                {"stages": provider_errors},
                                "error",
                            )
                        after = (await api("GET", path))["state_snapshot"]
                        rows, count = replay.qa_rows(dsn, call)
                        observed = {"booking_count": count}
                        for slot, field in (("pickup", "pickup_id"), ("dropoff", "destination_id")):
                            if slot in after["route"]:
                                observed[field] = place_id(after["route"][slot])
                        kinds = [
                            REPLIES[stage.removeprefix("graph.reply.")]
                            for event in events
                            if (stage := event["stage"]).startswith("graph.reply.")
                            and stage.removeprefix("graph.reply.") in REPLIES
                        ]
                        if not kinds and any(e["stage"] == "graph.address_lookup.unavailable" for e in events):
                            kinds.append("RECOVERY_PROMPT")
                        intents = [e["intent"] for e in events if e["stage"] == "eval.intent"]
                        dispatch = [e for e in events if e["stage"] == "eval.dispatch"]
                        if dispatch:
                            observation["computation_time_ms"] = dispatch[-1]["elapsed_ms"]
                            if "constraint_violations" in dispatch[-1]:
                                observation["constraint_violations"] = dispatch[-1]["constraint_violations"]
                        if intents:
                            observed["intent"] = intents[-1]
                        if kinds:
                            observed["reply_kind"] = kinds[-1]
                        if reply.get("handoff_id"):
                            observed.update(handoff_status="WAITING", reply_kind="HANDOFF_WAITING")
                            handoff = reply["handoff_id"]
                            observation["handoff_requested"] = True
                        if count == 0:
                            observed["booking_code"] = "ABSENT"
                        elif proved:
                            match = receipts_match(rows, count, proved)
                            observed.update(
                                booking_matches_offer=match,
                                booking_code="PRESENT" if any(r["booking_code"] for r in rows) else "ABSENT",
                            )
                            if match:
                                observed["vehicle_category"] = rows[0]["vehicle_category"]
                        elif count == 1 and offer:
                            row = replay.verify_booking(rows, offer[0], wire_turn, offer[1])
                            booked = await api("GET", "bookings/" + str(row["id"]))
                            observed.update(
                                booking_code="PRESENT" if row["booking_code"] else "ABSENT",
                                booking_matches_offer=(
                                    str(row["selected_option_id"]) == offer[2]
                                    and booked["selected_option_id"] == offer[2]
                                    and booked["booking_code"] == row["booking_code"]
                                    and booked["dispatch_mode"] == "SIMULATED"
                                ),
                            )
                            observed["vehicle_category"] = booked["vehicle_category"]
                            if observed["booking_matches_offer"] and row["booking_code"]:
                                proved[str(row["id"])] = booking_receipt(row)
                                span(key, "db.consent_proof", stamp(time.perf_counter()), proved[str(row["id"])].copy())
                                observation["result_ms"] = stamp(time.perf_counter())
                                eta = (booked.get("dispatch_snapshot") or {}).get("eta_s")
                                if type(eta) is int:
                                    observation["estimated_pickup_time_ms"] = eta * 1000
                                if fired:
                                    observed["reconciliation_performed"] = any(
                                        event["stage"] == "graph.db.reconcile" and event.get("ok") for event in events
                                    )
                        if "request_start_ms" not in observation:
                            observation["request_start_ms"] = begin
                        if any(event["stage"] == "graph.reply.no_vehicle_options" for event in events):
                            observation["has_eligible_offer"] = False
                        if after.get("current_quote_id"):
                            quote = await api("GET", "quotes/" + after["current_quote_id"])
                            if quote.get("status") == "READY":
                                observed.update(quote_status="ACTIVE", offer_count=len(quote["options"]))
                                observation["has_eligible_offer"] = bool(quote["options"])
                        if after.get("current_confirmation_request_id") and reply.get("context_revision") is not None:
                            cid = after["current_confirmation_request_id"]
                            confirmation = await api("GET", "confirmation-requests/" + cid)
                            if confirmation.get("selected_option_id"):
                                offer = reply, cid, confirmation["selected_option_id"]
                                observed.update(
                                    offer_presented=True, vehicle_category=confirmation.get("vehicle_category")
                                )
                        turn = {
                            "turn_id": key,
                            "observed": observed,
                            "reply": reply.get("text"),
                            "state_before": before,
                            "state_before_key": semantic_state_key(before),
                            "tool_calls": [
                                {"operation": e["operation"], "arguments": e["arguments"]}
                                for e in events
                                if e["stage"] == "eval.tool"
                            ],
                            "tool_trace_complete": True,
                            "state_after": after,
                        }
                        if reply.get("transcript") is not None:
                            turn["transcript"] = reply["transcript"]
                        if mode == "audio":
                            turn["transcript_final_ms"] = peer.final_time
                            if peer.speech_end is not None:
                                turn["speech_end_ms"] = peer.speech_end
                                span(
                                    key,
                                    "client.speech_end",
                                    peer.speech_end,
                                    {
                                        "clock": "perf_counter",
                                        "source": "sent annotated final speech frame",
                                        "resolution_ms": 20,
                                    },
                                )
                            if peer.onset is not None and reply.get("text"):
                                turn["useful_playback_ms"] = stamp(peer.onset)
                                span(
                                    key,
                                    "client.playback",
                                    turn["useful_playback_ms"],
                                    {
                                        "clock": "PortAudio DAC mapped to perf_counter",
                                        "source": "QA player first nonzero PCM, response buffered",
                                    },
                                )
                        span(
                            key,
                            "input.commit",
                            committed,
                            {"clock": "perf_counter", "start_ms": begin, "end_ms": committed},
                        )
                        span(key, "db.booking_count", stamp(time.perf_counter()), observed.copy())
                        observation["outcome"] = observed.copy()
                        units = {k: meter.usage[k] - previous_units[k] for k in DIMENSIONS}
                        turn["usage"] = units
                        turn_cost = cost_breakdown(
                            req.get("qa_conditions", {}).get("price_card"),
                            meter,
                            time.perf_counter() - turn_started,
                            units=units,
                            tokens=meter.tokens[token_count:],
                        )
                        if turn_cost:
                            turn["cost_breakdown"] = turn_cost
                        return turn

                    await traverse(case, inputs, perform, observation["turns"])
                    observation.setdefault("handoff_requested", False)
                    observation.setdefault("operator_claimed", False)
            finally:
                try:
                    await api("POST", path + "/end", {"reason": "CUSTOMER_ENDED"})
                finally:
                    rows, count = replay.qa_rows(dsn, call)
                    observation.setdefault("outcome", {})["booking_count"] = count
                    observation["transaction_verified"] = receipts_match(rows, count, proved)
                    if observation["transaction_verified"]:
                        observation["booking_before_consent"] = False
                    span(None, "db.final_count", stamp(time.perf_counter()), {"count": count, "proved": len(proved)})
    finally:
        for e in trace:
            end = e["at_unix_ms"] - wall_start
            details = {
                k: v for k, v in e.items() if k not in {"call_id", "turn_id", "response_id", "stage", "at_unix_ms"}
            }
            details.update(clock="backend Unix wall time", end_ms=end)
            if "elapsed_ms" in e:
                details["start_ms"] = end - e["elapsed_ms"]
            span(
                bindings.get(e.get("turn_id")),
                e["stage"],
                end,
                details,
                "error" if e.get("ok") is False else "observed",
            )


def database_snapshot(dsn, replay):
    """Check local simulation-only schema and fingerprint the starting fleet and fare rules."""
    from urllib.parse import urlsplit

    import psycopg
    from psycopg import sql

    name = replay.qa_database(dsn)
    if urlsplit(dsn).query or not name.startswith("gsm08_eval_"):
        raise ValueError("Use a loopback QA URL without query parameters")
    h = hashlib.sha256()
    with psycopg.connect(dsn, connect_timeout=5) as db:
        db.read_only = True
        if db.execute("SELECT enum_range(NULL::dispatch_mode)::text").fetchone()[0] != "{SIMULATED}":
            raise ValueError("QA must only permit simulated dispatch")
        if db.execute("SELECT EXISTS (SELECT 1 FROM call_sessions)").fetchone()[0]:
            raise ValueError("Fixture snapshot must contain zero prior calls")
        for table in ("fleet_vehicles", "pricing_policies", "service_types"):
            query = sql.SQL('SELECT row_to_json(t)::text FROM {} t ORDER BY row_to_json(t)::text COLLATE "C"').format(
                sql.Identifier(table)
            )
            for (row,) in db.execute(query):
                h.update((table + "\n" + row + "\n").encode())
    return h.hexdigest()


def cost_breakdown(card, meter, elapsed_seconds, *, units=None, tokens=None):
    """Only multiply covered, observed units by an explicit price in the approved rate card."""
    if not card:
        return None
    units = meter.usage if units is None else units
    tokens = meter.tokens if tokens is None else tokens
    components = {}
    prices = card["unit_prices"]

    def add(name, key, amount):
        if key in prices:
            components[name] = {"amount": amount * prices[key], "basis": "estimated"}

    add("stt", "stt_per_second", units["stt_seconds"])
    add("tts", "tts_per_character", units["tts_characters"])
    add("tool", "map_per_request", units["map_requests"])
    add("infrastructure", "infrastructure_per_second", elapsed_seconds)
    if (
        {"llm_per_input_token", "llm_per_output_token"} <= prices.keys()
        and len(tokens) == units["llm_requests"]
        and all(
            all(type(row.get(k)) is int and row[k] >= 0 for k in ("prompt_tokens", "completion_tokens"))
            for row in tokens
        )
    ):
        components["llm"] = {
            "basis": "estimated",
            "amount": sum(
                t["prompt_tokens"] * prices["llm_per_input_token"]
                + t["completion_tokens"] * prices["llm_per_output_token"]
                for t in tokens
            ),
        }
    return {"currency": "USD", "price_revision": card["price_revision"], "components": components}


def execute(req, replay, dsn, profile, conditions):
    limits = req["reservation"]
    if (
        limits.keys() != {"attempts", *DIMENSIONS}
        or limits["attempts"] != 1
        or any(type(value) is not int or value < 0 for value in limits.values())
    ):
        raise ValueError("Invalid journey reservation")
    started = time.perf_counter()
    meter = Meter(limits)
    obs, spans = {"turns": []}, []
    response = {"usage": meter.usage, "observation": obs, "spans": spans}
    fixture = req["fixture"]
    supported = (
        req["mode"] in {"audio", "transcript"}
        and not req["browser"]
        and "turns" in req["case"]
        and fixture
        and set(fixture["initial_state"]) == {"clock_utc", "clock_mode"}
        and fixture["initial_state"]["clock_mode"] == "live_wall_clock"
        and all(f["stage"] == "BOOKING" and f["effect"] == "RESPONSE_DROPPED_AFTER_COMMIT" for f in fixture["faults"])
        and all(t["action"]["kind"] in {"SAY", "OPERATOR_CLAIM"} for t in req["case"]["turns"])
    )
    if not supported:
        return {
            **response,
            "execution_status": "unavailable",
            "failure_kind": "unsupported",
            "reason": "Requires a fresh seeded fleet fixture and supported session actions",
        }
    child = None
    try:
        if (
            meter.limits["llm_requests"] == 0
            or req["mode"] == "audio"
            and any(limits[k] == 0 for k in ("tts_characters", "stt_seconds"))
        ):
            raise BudgetExceededError()
        name = attempt_db_name(req["run_id"], req["attempt_id"])
        child = clone_database(dsn, replay, name)
        if database_snapshot(child, replay) != conditions["template_sha256"]:
            raise ValueError("QA template changed while creating attempt")
        with TemporaryDirectory(prefix="gsm08-journey-") as private:
            asyncio.run(attempt(req, child, replay, Path(private), profile, meter, obs, spans))
        if meter.blocked:
            raise BudgetExceededError()
        if meter.provider_failed:
            obs["provider_error_observed"] = True
        obs["reliable"] = not meter.provider_failed
    except Exception as exc:
        if meter.blocked or isinstance(exc, (BudgetExceededError, replay.BudgetError)):
            kind, reason = "budget", "Reserved provider units exhausted"
        elif meter.provider_failed or isinstance(exc, replay.ProviderError):
            kind, reason = "provider", "QA provider failed"
            obs["reliable"] = False
        else:
            kind = "harness"
            reason = (
                "Journey turn limit reached"
                if str(exc) == "Journey turn limit reached"
                else ("Unable to complete or verify journey (" + type(exc).__name__ + ")")
            )
        response.update(execution_status="error", failure_kind=kind, reason=reason)
    finally:
        if child is not None:
            try:
                discard_clone(dsn, child, name, replay)
            except Exception:
                response.update(
                    execution_status="error", failure_kind="harness", reason="Attempt database cleanup pending: " + name
                )
    cost = cost_breakdown(conditions.get("price_card"), meter, time.perf_counter() - started)
    if cost:
        obs["cost_breakdown"] = cost
        if set(cost["components"]) == {"stt", "tts", "llm", "tool", "infrastructure"}:
            obs["cost"] = sum(component["amount"] for component in cost["components"].values())
    if spans:
        obs["provider_observed"] = any(meter.usage[k] for k in DIMENSIONS)
        spans.append(
            {
                "span_id": "session-usage",
                "stage": "provider.reservation",
                "turn_id": None,
                "at_ms": None,
                "status": "observed",
                "data": {"scope": "attempt", "units": dict(meter.usage), "models": profile},
            }
        )
    spans.sort(key=lambda item: (item.get("at_ms") is None, item.get("at_ms") or 0))
    return response


def main():
    import subprocess
    from contextlib import redirect_stdout
    from importlib.metadata import version

    from qa_stt import _checkout_identity

    req = json.load(sys.stdin)
    environment = os.environ["GSM_RELEASE_QA_ENVIRONMENT"]
    if not environment.strip() or req["environment"] != environment:
        raise ValueError("Unexpected QA environment")
    checkout = Path(os.environ["GSM_RELEASE_PRODUCT_CHECKOUT"]).resolve(strict=True)
    harness = Path(__file__).resolve().parents[2]
    runtime = _checkout_identity(checkout)
    clean = subprocess.run(
        [
            "git",
            "-c",
            "safe.directory=" + checkout.as_posix(),
            "status",
            "--porcelain",
            "--",
            "docs/contracts/reference",
        ],
        cwd=checkout,
        capture_output=True,
        check=True,
    )
    if clean.stdout.strip():
        raise ValueError("Product wire contract must be clean")
    with redirect_stdout(sys.stderr):
        sys.path.insert(0, str(harness))
        from eval.voice import voice_replay as replay

        sys.path.insert(0, str(checkout))
        from src.config import get_settings
        from src.services.voice_booking.google import GoogleVoiceSettings
        from src.services.voice_booking.host import configured_host
        from src.services.voice_booking.support import setting

        contract = json.loads(
            (checkout / "docs/contracts/reference/voice-events.schema.json").read_text(encoding="utf-8")
        )
        if contract["$defs"]["client_session_start"]["properties"]["version"].get("const") != "1.0":
            raise ValueError("Unsupported product voice protocol")
        dsn = os.environ["GSM_VOICE_EVAL_QA_DB_DSN"]
        if not replay.qa_database(dsn).startswith("gsm08_eval_template_"):
            raise ValueError("Use an isolated QA template database")
        for name in ("GSM_SEED_CUSTOMER_EMAIL", "GSM_SEED_CUSTOMER_PASSWORD"):
            if not os.getenv(name):
                raise ValueError("Missing customer identity on QA")
        settings = get_settings()
        cfg = GoogleVoiceSettings.from_env(setting)
        project = os.environ["GSM_RELEASE_GOOGLE_QA_PROJECT"]
        if (
            not project
            or cfg.project != project
            or cfg.quota_project not in ("", project)
            or settings.gsm_map_provider != "VIETMAP"
            or not settings.vietmap_api_key.get_secret_value()
        ):
            raise ValueError("Require approved Google project and VietMap credentials")
        runtime_host = configured_host(settings)
        try:
            if not callable(getattr(runtime_host.nlu, "complete", None)):
                raise ValueError("Unsupported product LLM transport for protocol adapter v1")
            profile = {
                "stt_provider": "google",
                "stt_model": cfg.stt_model,
                "stt_region": cfg.stt_location,
                "tts_provider": "google",
                "tts_voice": cfg.tts_voice,
                **llm_profile(settings, runtime_host),
                "map_provider": settings.gsm_map_provider,
            }
        finally:
            runtime_host.close()
        conditions = {
            "workload": "stateful-voice-session",
            "protocol": PROTOCOL,
            "clock": "live-wall-clock",
            "playback_strategy": "QA client buffers validated response PCM before device playback",
            "concurrency": 1,
            "template_sha256": database_snapshot(dsn, replay),
            "python": platform.python_version(),
            "speech_sdk": version("google-cloud-speech"),
        }
        if card_path := os.getenv("GSM_RELEASE_PRICE_CARD"):
            card = json.loads(Path(card_path).read_text(encoding="utf-8-sig"))
            if (
                set(card) != {"currency", "price_revision", "unit_prices"}
                or card["currency"] != "USD"
                or not isinstance(card["price_revision"], str)
                or not card["price_revision"]
                or not isinstance(card["unit_prices"], dict)
                or set(card["unit_prices"])
                - {
                    "stt_per_second",
                    "tts_per_character",
                    "map_per_request",
                    "infrastructure_per_second",
                    "llm_per_input_token",
                    "llm_per_output_token",
                }
                or any(
                    type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in card["unit_prices"].values()
                )
            ):
                raise ValueError("Invalid QA price card")
            conditions["price_card"] = card
        caps = {
            "actions": ["SAY"],
            "fixtures": True,
            "fixture_state": ["clock_utc", "clock_mode"],
            "required_clock_mode": "live_wall_clock",
            "faults": ["BOOKING:RESPONSE_DROPPED_AFTER_COMMIT"],
        }
        if os.getenv("GSM_SEED_OPERATOR_EMAIL") and os.getenv("GSM_SEED_OPERATOR_PASSWORD"):
            caps["actions"].append("OPERATOR_CLAIM")
        modes = {"transcript": caps}
        try:
            import sounddevice as sd

            sd.check_output_settings(samplerate=16000, channels=1, dtype="int16")
            modes["audio"] = {**caps, "measurements": ["playback"]}
            conditions["playback"] = (
                "PortAudio " + version("sounddevice") + ": " + sd.query_devices(kind="output")["name"]
            )
        except (ImportError, OSError, ValueError):
            conditions["playback"] = "unavailable"
        except Exception as exc:
            if type(exc).__name__ != "PortAudioError":
                raise
            conditions["playback"] = "unavailable"
        if req["action"] == "preflight":
            response = {
                "environment": environment,
                "qa_conditions": conditions,
                "qa_isolated": True,
                "quota_enforced": True,
                "budget_dimensions": list(DIMENSIONS),
                "modes": modes,
            }
        elif req["action"] == "attempt" and req["mode"] in modes:
            if (
                conditions != req.get("qa_conditions")
                or runtime != {"backend": req["release"]["builds"]["backend"]}
                or profile != req["release"]["provider_profile"]
            ):
                raise ValueError("Pinned QA conditions, build or provider profile changed")
            response = execute(req, replay, dsn, profile, conditions)
        else:
            raise ValueError("Unsupported request or unavailable audio device")
    json.dump({**response, "runtime": runtime, "provider_profile": profile}, sys.stdout, allow_nan=False)


if __name__ == "__main__":
    main()
