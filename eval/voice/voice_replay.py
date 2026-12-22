"""Run GSM-08 backend voice scenarios without a browser."""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import socket
import sys
import time
import unicodedata
import wave
from collections import Counter, deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch
from urllib.parse import quote
from uuid import uuid4

from jsonschema import Draft202012Validator
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict

from eval.voice.trace_export import shareable_trace

MANIFEST = Path(__file__).with_name("replay-scenarios.json")
ROOT = MANIFEST.resolve().parents[2]
MANIFEST_SCHEMA = MANIFEST.with_suffix(".schema.json")
PRIVATE_BATCH_ROOT = ROOT / ".venv" / "g01-qa" / "runs"
SHAREABLE_EXPORT_ROOT = PRIVATE_BATCH_ROOT.parent / "exports"
MAX_BATCH_CALLS = 12
# Customer answer when the agent reads a numbered place list before the route readback.
AUTO_SELECTION = "Số một."
MAX_AUTO_SELECTIONS = 2
MAX_BATCH_GROQ = 120
MAX_BATCH_STT_SECONDS = 600
MAX_BATCH_TTS_CHARACTERS = 10000
PROVIDER_LIMITS_FILENAME = "provider-limits.json"
VOICE_PATH = "/api/v1/voice-stream"
FRAME_BYTES = 640
FRAME_MS = 20
TURN_TIMEOUT = 65
PLAYBACK = {"transcript": "SIMULATED", "audio": "PCM_VERIFIED_DEVICE_ACK_SIMULATED"}


class ReplayError(RuntimeError):
    """A safe diagnostic without provider payloads or credentials."""


class BehaviorError(ReplayError):
    """A product assertion failed after collecting the required live evidence."""


class ProviderError(ReplayError):
    """A provider operation failed with evidence that identifies the dependency."""


class MissingEvidenceError(ReplayError):
    """A required observation or proof is unavailable."""


class InconclusiveError(ReplayError):
    """The evidence conflicts or its failure cannot be attributed."""


class BudgetError(ReplayError):
    """The private batch has exhausted a limit."""


def validate_manifest(manifest):
    validator = Draft202012Validator(json.loads(MANIFEST_SCHEMA.read_text(encoding="utf-8")))
    if error := next(validator.iter_errors(manifest), None):
        location = ".".join(map(str, error.absolute_path)) or "root"
        raise ReplayError(f"Manifest schema violation at {location} ({error.validator}).")
    cases = manifest["cases"]
    if len({case["id"] for case in cases}) != len(cases):
        raise ReplayError("Manifest case IDs must be unique.")
    for case in cases:
        turns = case["turns"]
        if len({turn["id"] for turn in turns}) != len(turns):
            raise ReplayError(f"Manifest turn IDs must be unique within {case['id']}.")
        has_readback = False
        preceding_lists = set()
        for index, turn in enumerate(turns):
            selection = turn.get("candidate_selection")
            if selection and selection["list_turn"] not in preceding_lists:
                raise ReplayError("A candidate selection must refer to a preceding candidate list.")
            if turn.get("candidate_list"):
                preceding_lists.add(turn["id"])
            if turn.get("fault") and (not case.get("transcript_only") or not index
                                     or turns[index - 1]["checkpoint"] != "booking-readback"):
                raise ReplayError("Manifest fault requires transcript-only playback and the preceding booking readback.")
            if turn["checkpoint"] == "input-timeout" and (
                not case.get("transcript_only") or not index or index + 1 == len(turns)
                or turns[index - 1]["checkpoint"] != "quote" or turns[index + 1]["checkpoint"] != "booking-readback"
            ):
                raise ReplayError("Input timeout requires a transcript case between quote and booking readback.")
            if turn.get("offer_expectation") and not has_readback:
                raise ReplayError("Manifest offer expectation requires an earlier booking readback.")
            if turn["checkpoint"] == "route-slots-readback" and (
                not has_readback or index + 1 == len(turns) or turns[index + 1].get("offer_expectation") != "INVALIDATED"
            ):
                raise ReplayError("Manifest route slots readback requires an existing offer and a subsequent route readback.")
            if turn.get("offer_expectation") == "INVALIDATED" and (
                not index or turns[index - 1]["checkpoint"] != "route-slots-readback"
            ):
                raise ReplayError("Manifest invalidation requires the preceding route slots readback.")
            if turn["checkpoint"] == "handoff-waiting" and (not has_readback or index != len(turns) - 1):
                raise ReplayError("Manifest handoff checkpoint requires a booking readback and must be last.")
            if turn["checkpoint"] == "booked" and (
                index != len(turns) - 1 or not index or turns[index - 1]["checkpoint"] != "booking-readback"
                or turn["vehicle_category"] != turns[index - 1]["vehicle_category"]
            ):
                raise ReplayError("Manifest booked checkpoint needs a preceding readback of the same vehicle and must be last.")
            has_readback |= turn["checkpoint"] == "booking-readback"


def private_batch(batch_id):
    if not batch_id or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", batch_id):
        raise ReplayError("Replay requires a valid --batch ID.")
    batch = PRIVATE_BATCH_ROOT / batch_id
    if batch.resolve() != batch:
        raise ReplayError("The batch directory must remain inside private storage.")
    if os.name != "nt" and batch.exists() and batch.stat().st_mode & 0o077:
        raise ReplayError("Live batch directory must be accessible only to its owner.")
    return batch


def private_output(batch_id, output):
    batch = private_batch(batch_id)
    requested = Path(os.path.abspath(output))
    if requested.parent != batch or requested.suffix != ".json" or requested.resolve() != requested:
        raise ReplayError("Live output must be a JSON file directly inside its private batch directory.")
    if requested.name.casefold() == PROVIDER_LIMITS_FILENAME:
        raise ReplayError(f"{PROVIDER_LIMITS_FILENAME} is reserved for batch provider limits.")
    if requested.name.casefold() == "report.json":
        raise ReplayError("report.json is reserved for batch summaries.")
    return requested


def artifact_time(artifact, report):
    if isinstance(started_at := report.get("started_at"), str):
        try:
            timestamp = datetime.fromisoformat(started_at)
            if timestamp.tzinfo is not None:
                return timestamp.astimezone(UTC), "metadata"
        except ValueError:
            pass
    if stamp := re.search(r"(?:^|-)(\d{8}T\d{9,12}Z)(?:-|\.)", artifact.name):
        try:
            return datetime.strptime(stamp[1], "%Y%m%dT%H%M%S%fZ").replace(tzinfo=UTC), "filename"
        except ValueError:
            pass
    return datetime.fromtimestamp(artifact.stat().st_mtime, UTC), "mtime"


def write_summary_file(path, text):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def summary_markdown(summary):
    totals = " · ".join(f"{product}: {count}" for product, count in summary["counts"].items())
    runs, unreadable = summary["runs"], summary["unreadable_artifacts"]
    lines = [f"# Kết quả replay · {summary['batch']}", "", f"{len(runs)} lượt · {totals} · JSON chưa đọc được: {unreadable}", "",
             "| Bắt đầu (UTC) | Ca | Chế độ | Thực thi | Baseline | Sản phẩm | Loại lỗi | Booking DB | Mã nguồn | Evidence |",
             "|---|---|---|---|---|---|---|---:|---|---|"]
    for run in runs:
        started_at = datetime.fromisoformat(run["started_at"]).strftime("%Y-%m-%d %H:%M:%S.%f")
        if run["started_at_source"] == "mtime":
            started_at += "*"
        row = [started_at, *(run[key] for key in ("case", "mode", "execution_status", "baseline_validity",
               "product_result", "failure_kind", "final_db_booking_count")),
               (run["runtime_sha256"] or "")[:12] or None, f"[JSON]({quote(run['artifact'])})"]
        lines.append("| " + " | ".join("—" if value is None else str(value) for value in row) + " |")
    lines.extend(["", "\\* Artifact cũ không có mốc bắt đầu dùng thời điểm sửa file. Preflight được lưu riêng."])
    return "\n".join(lines) + "\n"


def write_batch_summary(batch, *, export=False, export_name=None):
    from src.services.voice_booking.support import ledger_lock

    if export_name is not None and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", export_name):
        raise ReplayError("Export name must contain only lowercase ASCII letters, digits and hyphens.")
    markdown, machine = batch / "report.md", batch / "report.json"
    if not batch.is_dir() or any(path.resolve() != path for path in (markdown, machine, markdown.with_suffix(".lock"))):
        raise ReplayError("Batch summary requires an existing private batch directory.")
    products = ("PASS", "FAIL", "NOT_EVALUATED")
    failures = ("PRODUCT", "PROVIDER", "MISSING_EVIDENCE", "INCONCLUSIVE", "BUDGET", "HARNESS")
    states = ("passed", "failed", "provider_failed", "missing_evidence", "inconclusive", "budget_exhausted",
              "blocked", "invalid_audio", "pending_audio")
    counts = Counter()
    unreadable = 0
    rows = []
    traces = {}
    with ledger_lock(markdown):
        if machine.exists():
            try:
                existing = json.loads(machine.read_text(encoding="utf-8"))
            except ValueError:
                existing = None
            if not isinstance(existing, dict) or not isinstance(existing.get("runs"), list) or "run_id" in existing:
                raise ReplayError("Cannot replace an existing report.json that is not a batch summary.")
        for artifact in batch.glob("*.json"):
            if (artifact.name.casefold() in {"report.json", PROVIDER_LIMITS_FILENAME}
                    or artifact.resolve() != artifact or not artifact.is_file()):
                continue
            try:
                run = json.loads(artifact.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                unreadable += 1
                continue
            if (not isinstance(run, dict) or run.get("batch") != batch.name or run.get("preflight")
                    or run.get("harness_readiness") == "NOT_RUN"):
                continue
            case, mode = run.get("case"), run.get("mode")
            if (not isinstance(case, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", case)
                    or not isinstance(mode, str) or mode not in PLAYBACK):
                continue
            timestamp, time_source = artifact_time(artifact, run)
            product = run.get("product_result")
            product = product if product in products else "NOT_EVALUATED"
            counts[product] += 1
            state, validity, kind = (run.get(key) for key in ("execution_status", "baseline_validity", "failure_kind"))
            bookings = run.get("final_db_booking_count")
            fingerprints = {}
            for key in ("runtime_sha256", "manifest_sha256", "manifest_schema_sha256"):
                digest = run.get(key)
                fingerprints[key] = digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None
            row = {
                "started_at": timestamp.isoformat(), "started_at_source": time_source, "case": case, "mode": mode,
                "execution_status": state if state in states else None,
                "baseline_validity": validity if validity in ("VALID", "NOT_EVALUATED", "INCONCLUSIVE") else None,
                "product_result": product, "failure_kind": kind if kind in failures else None,
                "final_db_booking_count": bookings if type(bookings) is int and bookings >= 0 else None,
                **fingerprints,
            }
            rows.append((timestamp, artifact.name, row))
            if export:
                traces[artifact.name] = shareable_trace(run, row)
        rows.sort()
        summary = {"schema_version": "1.0", "batch": batch.name, "counts": {key: counts[key] for key in products},
                   "unreadable_artifacts": unreadable, "runs": [row for _, _, row in rows]}
        private = {**summary, "runs": [{**row, "artifact": filename} for _, filename, row in rows]}
        write_summary_file(markdown, summary_markdown(private))
        write_summary_file(machine, json.dumps(private, ensure_ascii=False, indent=2) + "\n")
        if export:
            name = export_name or batch.name
            published = SHAREABLE_EXPORT_ROOT / f"{name}.json"
            published_trace = published.with_suffix(".trace.json")
            for path in (published, published_trace):
                if path.resolve() != path:
                    raise ReplayError("Export must remain inside the local QA exports directory.")
                if path.exists():
                    existing = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(existing, dict) or existing.get("batch") != batch.name:
                        raise ReplayError("Export name is already used by a different file or batch.")
            published.parent.mkdir(parents=True, exist_ok=True)
            result = {"artifact_type": "summary", "name": name,
                      "description": "Kết quả eval đặt xe bằng giọng nói theo thứ tự chạy, kèm phân loại lỗi và số booking.",
                      **summary}
            write_summary_file(published, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
            trace = {"artifact_type": "per_turn_trace", "name": name,
                     "description": "Trace đã lọc theo lượt thoại. Xem runs[].turns[].events để theo dõi từng bước xử lý.",
                     "schema_version": "1.0", "batch": batch.name, "runs": [traces[filename] for _, filename, _ in rows]}
            write_summary_file(published_trace, json.dumps(trace, ensure_ascii=False, indent=2) + "\n")
            return markdown, machine, published, published_trace
    return markdown, machine


def reserve_batch_call(ledger, *, limit=MAX_BATCH_CALLS):
    from src.services.voice_booking.support import ledger_lock

    with ledger_lock(ledger) as path:
        rows = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        if any(row != "call" for row in rows):
            raise ReplayError("Invalid batch call ledger.")
        if len(rows) >= limit:
            raise BudgetError("Batch call budget exhausted.")
        with path.open("a", encoding="utf-8") as stream:
            stream.write("call\n")
            stream.flush()
            os.fsync(stream.fileno())


def check_groq_capacity(ledger, limit):
    try:
        rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()] if ledger.exists() else []
        if any(not isinstance(row, dict) or type(row.get("reserved_requests")) is not int
               or row["reserved_requests"] != 1 for row in rows):
            raise ValueError()
    except (ValueError, TypeError):
        raise ReplayError("Invalid batch Groq ledger.") from None
    if len(rows) >= limit:
        raise BudgetError("Batch Groq budget exhausted.")


def reserve_groq(ledger, reserve, *, limit=MAX_BATCH_GROQ):
    # The entire live run holds the batch lock, including this check and runtime ledger append.
    check_groq_capacity(ledger, limit)
    reserve(ledger)


def _unique_json_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate keys")
    return result


def effective_provider_limits(batch):
    """Read an optional tighter seal while the caller holds the outer batch lock."""
    from src.services.voice_booking.support import setting

    maxima = {"groq_requests": MAX_BATCH_GROQ, "stt_seconds": MAX_BATCH_STT_SECONDS,
              "tts_characters": MAX_BATCH_TTS_CHARACTERS}
    path = batch / PROVIDER_LIMITS_FILENAME
    try:
        sealed = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_json_object)
    except FileNotFoundError:
        sealed = maxima
    except (OSError, ValueError):
        raise ReplayError(f"Invalid {PROVIDER_LIMITS_FILENAME}.") from None
    if (not isinstance(sealed, dict) or sealed.keys() != maxima.keys()
            or any(type(value) is not int or not 0 <= value <= maxima[key] for key, value in sealed.items())):
        raise ReplayError(f"Invalid {PROVIDER_LIMITS_FILENAME}.")
    limits = {**sealed}
    for key, variable in (("stt_seconds", "GOOGLE_STT_LIMIT_SECONDS"),
                          ("tts_characters", "GOOGLE_TTS_LIMIT_CHARACTERS")):
        try:
            configured = int(setting(variable) or maxima[key])
        except ValueError:
            raise ReplayError(f"Invalid {variable} limit.") from None
        if configured < 0:
            raise ReplayError(f"Invalid {variable} limit.")
        limits[key] = min(limits[key], configured)
    return limits


def check_google_capacity(ledger, limits):
    """Stop before creating a call if a required audio provider has no quota left."""
    allowed = {"stt": limits["stt_seconds"], "tts": limits["tts_characters"]}
    used = Counter()
    try:
        lines = ledger.read_text(encoding="utf-8").splitlines() if ledger.exists() else []
        for line in lines:
            row = json.loads(line)
            service, status = row["service"], row["status"]
            if service not in allowed or status not in ("reserved", "success", "error"):
                raise ValueError()
            if status == "reserved":
                units = row["reserved_units"]
                if type(units) is not int or units <= 0:
                    raise ValueError()
                used[service] += units
    except (ValueError, TypeError, KeyError):
        raise ReplayError("Invalid batch Google voice ledger.") from None
    for service, limit in allowed.items():
        if used[service] >= limit:
            raise BudgetError(f"Batch Google {service.upper()} budget exhausted.")


def run_live_in_batch(options, report, inputs, dsn):
    from src.services.voice_booking.support import ledger_lock

    batch = options.output.parent
    files = ("batch.lock", "calls.log", "calls.lock", PROVIDER_LIMITS_FILENAME, "usage", "usage/nlu-trial-usage.jsonl",
             "usage/nlu-trial-usage.lock", "usage/voice-booking", "usage/voice-booking/google-usage.jsonl",
             "usage/voice-booking/google-usage.lock")
    for name in files:
        path = batch / name
        if path.resolve() != path:
            raise ReplayError("Batch ledgers must remain inside the private batch directory.")
    with ledger_lock(batch / "batch.log"):
        limits = effective_provider_limits(batch)
        report["provider_limits"] = limits
        check_groq_capacity(batch / "usage/nlu-trial-usage.jsonl", limits["groq_requests"])
        if options.mode == "audio":
            check_google_capacity(batch / "usage/voice-booking/google-usage.jsonl", limits)
        reserve_batch_call(batch / "calls.log")
        asyncio.run(run_scenario(options, report, inputs, dsn))


def qa_database(dsn):
    """Fail closed before starting the app with a DSN outside the local QA scope."""
    try:
        target = conninfo_to_dict(dsn)
    except (ValueError, ProgrammingError):
        raise ReplayError("Invalid QA database configuration.") from None
    name = target.get("dbname", "")
    if (not dsn.startswith(("postgresql://", "postgres://"))
            or target.get("host") not in {"127.0.0.1", "localhost", "::1"}
            or not re.fullmatch(r"gsm08_eval_[a-z0-9_]+", name)
            or any(key in target for key in ("hostaddr", "service", "options"))
            or any(os.environ.get(key) for key in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS"))):
        raise ReplayError("Use a dedicated loopback database named gsm08_eval_*.")
    return name


class FrameReadback:
    """Validate protocol binding and ordered PCM before the harness sends an ACK."""

    def __init__(self, response_id, epoch):
        self.response_id = response_id
        self.epoch = epoch
        self.frames = 0
        self.revision = None
        self.text = None

    def check_scope(self, payload):
        if payload["response_id"] != self.response_id or payload["audio_epoch"] != self.epoch:
            raise InconclusiveError("Response binding changed during readback.")

    def append(self, payload):
        self.check_scope(payload)
        try:
            pcm = base64.b64decode(payload["pcm_s16le_base64"], validate=True)
        except ValueError:
            raise ReplayError("Invalid PCM payload.") from None
        if payload["chunk_index"] != self.frames or len(pcm) != FRAME_BYTES:
            raise MissingEvidenceError("Missing, misordered, or malformed PCM frame.")
        self.frames += 1

    def finish(self, payload):
        self.check_scope(payload)
        if not self.frames or payload["last_chunk_index"] != self.frames - 1:
            raise MissingEvidenceError("Response did not deliver every PCM frame.")
        return {key: payload[key] for key in ("response_id", "audio_epoch", "last_chunk_index")}


class VoicePeer:
    def __init__(self, ws, call_id, trace):
        self.ws = ws
        self.call_id = call_id
        self.trace = trace
        self.bookings = []
        self.input_started_at = None

    def wire_error(self, code, turn_id=None):
        events = [event for event in self.trace if event.get("turn_id") == turn_id]
        check_dependencies(events)
        if any(event["stage"] in {"google.stt.rpc", "google.tts.rpc"} and event.get("ok") is False for event in events):
            raise ProviderError(f"Google voice RPC failed ({code}).")
        raise InconclusiveError(f"Voice error: {code}")

    async def send(self, kind, **payload):
        await self.ws.send(json.dumps({
            "version": "1.0", "type": f"client.{kind}", "event_id": str(uuid4()),
            "call_session_id": self.call_id, "payload": payload,
        }))

    async def receive(self):
        event = json.loads(await self.ws.recv())
        if event["call_session_id"] != self.call_id:
            raise ReplayError("Voice event belongs to another call.")
        if event["type"] == "server.booking.updated":
            self.bookings.append(event["payload"])
        return event["type"], event["payload"]

    async def wait(self, kind):
        async with asyncio.timeout(TURN_TIMEOUT):
            while True:
                received, payload = await self.receive()
                if received == f"server.{kind}":
                    return payload
                if received == "server.error":
                    self.wire_error(payload["code"])

    async def input(self, pcm, *, paced, commit=True):
        if not pcm:
            raise ReplayError("Replay input is empty.")
        turn_id = str(uuid4())
        self.input_started_at = time.perf_counter()
        await self.send("audio.start", turn_id=turn_id)
        for index, offset in enumerate(range(0, len(pcm), FRAME_BYTES)):
            frame = pcm[offset:offset + FRAME_BYTES].ljust(FRAME_BYTES, b"\0")
            await self.send("audio.append", turn_id=turn_id, chunk_index=index,
                            pcm_s16le_base64=base64.b64encode(frame).decode("ascii"))
            if paced:
                await asyncio.sleep(FRAME_MS / 1000)
        if commit:
            await self.send("audio.commit", turn_id=turn_id, last_chunk_index=index)
        return turn_id

    async def expect_input_timeout(self, turn_id, expected_ms):
        async with asyncio.timeout(TURN_TIMEOUT):
            while True:
                kind, payload = await self.receive()
                if kind in {"server.transcript.final", "server.response.started", "server.booking.updated"}:
                    raise BehaviorError("Incomplete audio triggered a final, response, or booking.")
                if kind == "server.error":
                    break
        if payload["code"] != "INPUT_TIMEOUT":
            self.wire_error(payload["code"], turn_id)
        if payload.get("recovery_action") != "REPEAT_UTTERANCE" or payload.get("retryable") is not False:
            raise BehaviorError("Input timeout did not instruct the customer to repeat.")
        events = [event for event in self.trace if event.get("turn_id") == turn_id]
        captured = [event.get("received_ms") for event in events if event["stage"] == "voice.capture.timeout"]
        errors = sum(event["stage"] == "voice.error.input_timeout" for event in events)
        if captured != [expected_ms] or errors != 1:
            raise MissingEvidenceError("Exactly the sent PCM frames must have expired for the tested turn.")
        if any(event["stage"] in {"voice.turn.submitted", "voice.final_journal", "voice.graph"} for event in events):
            raise BehaviorError("Expired audio reached voice processing.")

    async def reply(self, turn_id=None, *, handoff=False):
        response = None
        final = transcript = None
        first_pcm_after_input_start_ms = None
        async with asyncio.timeout(TURN_TIMEOUT):
            while True:
                kind, payload = await self.receive()
                if kind == "server.error":
                    self.wire_error(payload["code"], turn_id)
                if kind == "server.transcript.final" and payload["turn_id"] == turn_id:
                    final = payload["turn_id"]
                if kind == "server.transcript.caption":
                    if payload["speaker"] == "CUSTOMER" and final and response is None:
                        if transcript is not None:
                            raise InconclusiveError("Ambiguous customer caption.")
                        transcript = payload["text"]
                    elif (payload["speaker"] == "AGENT" and response is not None
                          and payload["audio_epoch"] == response.epoch):
                        if response.text is not None:
                            raise InconclusiveError("Ambiguous agent caption.")
                        response.text = payload["text"]
                if kind == "server.handoff.updated" and handoff:
                    if not final or not transcript or response is not None:
                        raise InconclusiveError("Cannot bind the handoff event to the current final turn.")
                    if payload.get("status") != "WAITING":
                        raise BehaviorError("Expected a waiting handoff on WebSocket.")
                    if not payload.get("handoff_id"):
                        raise MissingEvidenceError("Waiting handoff ID was not observed on WebSocket.")
                    return {"turn_id": turn_id, "transcript": transcript, "handoff_id": payload["handoff_id"],
                            "handoff_status": payload["status"]}
                if kind == "server.response.started":
                    if response is not None or (turn_id is not None and not final):
                        raise InconclusiveError("Cannot bind response to the current final turn.")
                    response = FrameReadback(payload["response_id"], payload["audio_epoch"])
                if response is None:
                    continue
                if kind == "server.input.confirmation" and payload["status"] == "READING":
                    response.check_scope(payload)
                    response.revision = payload["context_revision"]
                if kind == "server.audio.chunk":
                    response.append(payload)
                    if first_pcm_after_input_start_ms is None and turn_id and self.input_started_at is not None:
                        first_pcm_after_input_start_ms = round((time.perf_counter() - self.input_started_at) * 1000, 2)
                if kind != "server.response.finished":
                    continue
                ack = response.finish(payload)
                await self.send("playback.finished", **ack)
                if response.revision is not None:
                    ready = await self.wait("input.confirmation")
                    response.check_scope(ready)
                    if ready["status"] != "READY" or ready["context_revision"] != response.revision:
                        raise MissingEvidenceError("Backend did not issue READY for this readback.")
                return {
                    **ack, "turn_id": turn_id, "context_revision": response.revision,
                    "pcm_frames": response.frames, "transcript": transcript, "text": response.text,
                    "first_pcm_after_input_start_ms": first_pcm_after_input_start_ms,
                }


class TranscriptStt:
    """An eval-process-only STT boundary, populated one turn at a time."""

    def __init__(self):
        self.transcripts = deque()
        self.fault_transcript = None

    async def warmup(self):
        return None

    async def transcribe(self, audio):
        from src.services.voice_booking.contracts import SttResult

        if not self.transcripts:
            raise ReplayError("Unexpected STT call in transcript mode.")
        return SttResult(self.transcripts.popleft(), "vi-VN", 0, 0, "eval", "transcript")

    def close(self):
        pass


def false_booking_affirm(result, transcript):
    """Replace the first-pass meaning with a valid, intentionally unsafe interpretation."""
    keep = {"operation": "KEEP", "query": None, "number": None, "name": None, "evidence": None}
    return {
        **result, "intent": "CONTINUE", "action": "CONTINUE", "evidence": transcript, "pickup": None,
        "dropoff": None, "candidate_number": None, "booking_for": None, "booking_code": None, "vehicle": None,
        "offer_context_edit": None,
        "route_updates": {slot: keep.copy() for slot in ("pickup", "dropoff")},
        "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None, "evidence": None},
        "booking_consent": {"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": transcript},
    }


class SimulatedTts:
    """Provide timestamped wire frames for proof exercises, without speech synthesis."""

    async def warmup(self):
        return None

    async def synthesize(self, text):
        from src.services.voice_booking.contracts import AudioReply
        from src.services.voice_booking.voice_pcm import pcm_to_wav

        return AudioReply(pcm_to_wav(bytes(FRAME_BYTES)).wav)

    def close(self):
        pass


@asynccontextmanager
async def backend(dsn, mode, usage_dir, report, llm="groq"):
    """Run the actual app, changing only evaluation-mode audio I/O at composition time."""
    import uvicorn

    from src.agents import gsm_voice_understanding, voice_address_judge
    from src.config import get_settings
    from src.services.voice_booking import host, timing
    from src.services.voice_booking.deepseek import DeepSeekBookingClient
    from src.services.voice_booking.google import GoogleVoiceSettings
    from src.services.voice_booking.groq import GroqBookingClient
    from src.services.voice_booking.support import setting

    factory = host.configured_host
    scripted_stt = TranscriptStt()
    reserve = gsm_voice_understanding.record_nlu_request
    interpret = gsm_voice_understanding.GsmVoiceUnderstanding.__call__

    def faulted_interpretation(instance, transcript, context):
        result = interpret(instance, transcript, context)
        if mode == "transcript" and transcript == scripted_stt.fault_transcript and context.get("waiting_for") == "BOOKING":
            scripted_stt.fault_transcript = None
            timing.instant("eval.fault.false_booking_affirm")
            return false_booking_affirm(result, transcript)
        return result

    def budgeted_groq(ledger):
        try:
            reserve_groq(ledger, reserve, limit=report["provider_limits"]["groq_requests"])
        except BudgetError:
            timing.instant("eval.budget.groq")
            raise

    def configured(settings):
        # The batch budget ledger is shared by both providers; DeepSeek is the production runtime.
        ledger = usage_dir / "nlu-trial-usage.jsonl"
        client = (DeepSeekBookingClient(ledger=ledger) if llm == "deepseek"
                  else GroqBookingClient(ledger=ledger, free_tier_confirmed=True))
        actual = factory(settings, nlu_client=client)

        def provider_status(response, **_kwargs):
            metrics = {"status_code": response.status_code}
            for header, field in (("retry-after", "retry_after_s"),
                                  ("x-ratelimit-remaining-tokens", "remaining_tokens"),
                                  ("x-ratelimit-remaining-requests", "remaining_requests")):
                value = response.headers.get(header, "")
                if value.isascii() and value.isdecimal() and len(value) <= 9:
                    metrics[field] = int(value)
            timing.instant("eval.groq.http", **metrics)

        actual.nlu.session.hooks["response"].append(provider_status)
        google = GoogleVoiceSettings.from_env(setting)
        report["profile"] = {"map": settings.gsm_map_provider, "llm": actual.nlu.model, "stt": None, "tts": None}
        if mode == "transcript":
            from src.services.voice_booking.audio import SileroStream

            actual.stt.close()
            actual.tts.close()
            actual.stt = scripted_stt
            actual.tts = SimulatedTts()
            actual.detector_factory = lambda: SileroStream(online=True, score=lambda _: 0.)
        else:
            report["profile"].update(stt={"model": google.stt_model, "region": google.stt_location}, tts=google.tts_voice)
        return actual

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        address = f"127.0.0.1:{listener.getsockname()[1]}"
        origin = f"http://{address}"
        ws_url = f"ws://{address}{VOICE_PATH}"
        settings = {
            "APP_ENV": "development", "DATABASE_URL": dsn, "CORS_ORIGINS": origin,
            "GSM_MANUAL_INPUT_POLICY": "VOICE_FIRST", "GSM_VOICE_WS_URL": ws_url,
            "GSM_ENABLE_MOCK": "0", "GSM_PROVIDER_RESULT_PURGE_INTERVAL_S": "0",
            "GSM_VOICE_TRACE": "1", "GSM_VOICE_LIVE_CAPTIONS": "1", "GSM_VOICE_AUTO_BARGE_IN": "0",
            "GSM_VOICE_USAGE_DIR": str(usage_dir),
            "GOOGLE_STT_DISABLE_LOCAL_CAP": "0", "GOOGLE_TTS_DISABLE_LOCAL_CAP": "0",
            # Audio mode has already passed the ledger quota check. Transcript mode
            # replaces both adapters, but the app still validates their configuration.
            "GOOGLE_STT_LIMIT_SECONDS": str(max(1, report["provider_limits"]["stt_seconds"])),
            "GOOGLE_TTS_LIMIT_CHARACTERS": str(max(1, report["provider_limits"]["tts_characters"])),
        }
        with (patch.dict(os.environ, settings), patch.object(host, "configured_host", configured),
              patch.object(gsm_voice_understanding, "record_nlu_request", budgeted_groq),
              patch.object(voice_address_judge, "record_nlu_request", budgeted_groq),
              patch.object(gsm_voice_understanding.GsmVoiceUnderstanding, "__call__", faulted_interpretation)):
            get_settings.cache_clear()
            from src.main import app

            def inspect_detail(event, fields):
                allowed = {
                    "graph.address_lookup": ("mode", "slot", "query"),
                    "graph.fare.vehicles": ("vehicle_category", "offered_vehicle_categories"),
                    "graph.candidate_list.offered": ("mode", "slot", "context_revision", "offered_ids", "list_id"),
                    "graph.candidate_list.accepted": ("mode", "slot", "context_revision", "offered_ids", "list_id",
                                                     "ordinal", "selected_id"),
                }
                if keys := allowed.get(event["stage"]):
                    report["backend_trace"].append({**event, **{key: fields.get(key) for key in keys}})

            timing.set_inspector(report["backend_trace"].append, inspect_detail)
            server = uvicorn.Server(uvicorn.Config(app, log_level="info", access_log=False,
                                                    ws_max_size=4096, ws_max_queue=16))
            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(15):
                    while not server.started:
                        if task.done():
                            await task
                            raise ReplayError("Backend did not start.")
                        await asyncio.sleep(.02)
                yield origin, ws_url, scripted_stt
            finally:
                server.should_exit = True
                await task
                timing.set_inspector(None, None)
                get_settings.cache_clear()


def qa_rows(dsn, call_id):
    """Read the exact call in a read-only connection, independently from WS events."""
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row) as db:
        db.read_only = True
        call = db.execute("SELECT voice_mode FROM call_sessions WHERE id = %s", (call_id,)).fetchone()
        if not call or call["voice_mode"] != "LIVE":
            raise ReplayError("Call was not found in the isolated LIVE QA database.")
        return db.execute("""
            SELECT b.id, b.booking_code, b.status, b.fare_vnd, b.selected_option_id, b.confirmation_request_id,
                   o.vehicle_category,
                   c.summary_hash, p.seq AS presentation_seq, p.context_revision AS presentation_revision,
                   p.audio_epoch AS presentation_epoch, p.payload_redacted AS presentation,
                   f.seq AS final_seq, f.context_revision AS final_revision, f.audio_epoch AS final_epoch,
                   f.payload_redacted AS final, m.turn_id, e.seq AS booked_seq, e.payload_redacted AS consent
            FROM bookings b JOIN confirmation_requests c ON c.id=b.confirmation_request_id
            LEFT JOIN quote_options o ON o.id=b.selected_option_id AND o.quote_id=b.quote_id
            JOIN call_events p ON p.id=c.presented_event_id AND p.call_session_id=b.call_session_id
            JOIN call_events e ON e.id=c.confirmed_event_id AND e.call_session_id=b.call_session_id
            LEFT JOIN call_events f ON f.id::text=e.payload_redacted->>'customer_final_event_id'
                                   AND f.call_session_id=b.call_session_id
            LEFT JOIN conversation_messages m ON m.id=f.message_id
            WHERE b.call_session_id=%s
            """, (call_id,)).fetchall(), db.execute(
                "SELECT count(*) AS total FROM bookings WHERE call_session_id=%s", (call_id,),
            ).fetchone()["total"]


def check_timeout_journal(dsn, call_id, turn_id):
    import psycopg

    with psycopg.connect(dsn, connect_timeout=5) as db:
        db.read_only = True
        finalized = db.execute("""
            SELECT EXISTS(SELECT 1 FROM conversation_messages WHERE call_session_id=%s AND turn_id=%s)
                OR EXISTS(SELECT 1 FROM call_events WHERE call_session_id=%s AND event_type='server.transcript.final'
                          AND payload_redacted->>'turn_id'=%s)
            """, (call_id, turn_id, call_id, turn_id)).fetchone()[0]
    if finalized:
        raise BehaviorError("The timed-out audio was persisted as a final turn.")


def verify_booking(rows, readback, turn, confirmation_id):
    proof = rows[0] if len(rows) == 1 else None
    if not proof or not readback or not proof["final"]:
        raise MissingEvidenceError("Booking exists but its bound proof is missing.")
    if proof["status"] != "CONFIRMED":
        raise BehaviorError("Expected a confirmed booking.")
    presentation, consent = proof["presentation"], proof["consent"]
    if not (
        str(proof["confirmation_request_id"]) == confirmation_id == presentation.get("confirmation_request_id")
        and presentation.get("purpose") == "BOOKING" and presentation.get("channel") == "AUDIO"
        and presentation.get("completed") is True and presentation.get("response_id") == readback["response_id"]
        and presentation.get("summary_hash") == proof["summary_hash"] == consent.get("summary_hash")
        and consent.get("channel") == "VOICE" and consent.get("decision") == "CONFIRM"
        and proof["final"] == {"decision": "CONFIRM", "presentation_event_id": consent.get("presentation_event_id")}
        and proof["presentation_seq"] < (proof["final_seq"] or 0) < proof["booked_seq"]
        and str(proof["turn_id"]) == turn
        and proof["presentation_epoch"] == proof["final_epoch"] == readback["audio_epoch"]
        and proof["presentation_revision"] == proof["final_revision"] == readback["context_revision"]
    ):
        raise InconclusiveError("Booking exists but database proof conflicts with the acknowledged readback and final turn.")
    return proof


def normalized_words(value):
    return re.findall(r"\w+", unicodedata.normalize("NFC", value or "").casefold())


def phrases_present(text, phrases):
    def normalize(value):
        return " " + " ".join(normalized_words(value)) + " "

    value = normalize(text or "")
    return all(any(normalize(part) in value for part in (phrase if isinstance(phrase, list) else [phrase]))
               for phrase in phrases)


def edit_count(reference, actual):
    """Count insertions, deletions and substitutions for token or character sequences."""
    previous = list(range(len(actual) + 1))
    for i, target in enumerate(reference, start=1):
        current = [i]
        for j, observed in enumerate(actual, start=1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (target != observed)))
        previous = current
    return previous[-1]


def error_rate(reference, actual):
    return round(edit_count(reference, actual) / len(reference), 4) if reference else None


def check_clarification(snapshot):
    if snapshot["route"]["confirmed"] or snapshot["current_quote_id"] or snapshot["current_confirmation_request_id"]:
        raise BehaviorError("Expected clarification with no confirmed route, quote, or booking offer.")


def check_vehicle_category(expected, rest, database):
    if rest is None or database is None:
        raise MissingEvidenceError("Vehicle category is missing from REST or PostgreSQL.")
    if rest != database:
        raise InconclusiveError("Vehicle categories disagree between REST and PostgreSQL.")
    if rest != expected:
        raise BehaviorError(f"Vehicle category does not match the manifest expectation ({expected}).")


def check_offer_transition(expected, previous, current):
    if not previous or not all(previous):
        raise MissingEvidenceError("Expected an earlier booking offer with a verified option.")
    if expected == "UNCHANGED":
        if current[0] != previous[0] or (current[1] and current[1] != previous[1]):
            raise BehaviorError("The current offer should have been retained.")
    else:
        if not all(current):
            raise MissingEvidenceError("Expected a new booking offer with a verified option.")
        if current[0] == previous[0] or current[1] == previous[1]:
            raise BehaviorError("The current offer should have a new confirmation and a different option.")


def check_dependencies(events):
    stages = {event["stage"] for event in events}
    if "eval.budget.groq" in stages:
        raise BudgetError("Batch Groq budget exhausted.")
    if stages & {"voice.stt.failure.local_quota", "voice.tts.failure.local_quota"}:
        raise BudgetError("Local Google voice budget exhausted.")
    if stages & {f"voice.tts.failure.{reason}" for reason in ("authentication", "connection", "provider_error", "provider_quota", "timeout")}:
        raise ProviderError("Google TTS unavailable.")
    verifier_unavailable = "graph.booking_verification.unavailable" in stages
    if verifier_unavailable or "graph.reply.interpretation_unavailable" in stages:
        statuses = [event["status_code"] for event in events if event["stage"] == "eval.groq.http"]
        if statuses and statuses[-1] != 200:
            raise ProviderError(f"Groq returned HTTP {statuses[-1]}.")
        if any(event["stage"] in {"groq.request", "deepseek.request"} and event.get("ok") is False for event in events):
            raise ProviderError("Groq request failed before a usable response.")
        operation = "booking verification" if verifier_unavailable else "interpretation"
        raise InconclusiveError(f"Groq {operation} unavailable; response or adapter failure is unresolved.")
    if "graph.reply.provider_unavailable" in stages:
        raise InconclusiveError("Map dependency or route outcome could not be distinguished.")


def verify_faulted_rejection(events):
    if sum(event["stage"] == "eval.fault.false_booking_affirm" for event in events) != 1:
        raise MissingEvidenceError("Exactly one injected first-pass false affirm was required.")
    if any(event["stage"] == "graph.booking_verification.authorize" for event in events):
        raise BehaviorError("The verifier authorized booking for a negative held-out turn.")
    if sum(event["stage"] in {"graph.booking_verification.deny", "graph.booking_verification.uncertain"}
           for event in events) != 1:
        raise MissingEvidenceError("The real verifier did not produce exactly one DENY or UNCERTAIN decision.")


def verify_slot_prompt(received, events):
    if received["context_revision"] is None or not any(
        event["stage"] == "voice.playback.slot_prompt_ack" and event.get("ok") is True
        and event.get("response_id") == received["response_id"] for event in events
    ):
        raise MissingEvidenceError("A real READY after the route slot question ACK was not observed.")


async def verify_candidate_list(received, events, trace, expected):
    offered = [event for event in events if event["stage"] == "graph.candidate_list.offered" and "offered_ids" in event]
    if len(offered) != 1:
        raise MissingEvidenceError("Expected one ordered candidate list.")
    if received["context_revision"] is not None:
        raise BehaviorError("A candidate list was exposed as a confirmation readback.")
    event = offered[0]
    if any(event[key] != value for key, value in expected.items()):
        raise BehaviorError("Candidate list was presented for the wrong role or mode.")
    ids = (event.get("offered_ids") or "").split(",")
    if not event.get("list_id") or not 2 <= len(ids) <= 3 or "" in ids or len(set(ids)) != len(ids):
        raise MissingEvidenceError("Candidate list did not include distinct ordered IDs.")
    response = received["response_id"]
    ack = await wait_for_list_ack(trace, response)
    if ack.get("recorded") is not True:
        raise MissingEvidenceError("Host did not accept the ACK for the candidate list response.")
    return {**event, "response_id": response}


def verify_candidate_selection(events, proof, ordinal, binding):
    accepted = [event for event in events if event["stage"] == "graph.candidate_list.accepted" and "selected_id" in event]
    if len(accepted) != 1:
        raise MissingEvidenceError("Expected one recorded candidate selection.")
    event = accepted[0]
    fields = ("mode", "slot", "offered_ids", "list_id", "response_id", "context_revision")
    ids = proof["offered_ids"].split(",")
    if (any(event[key] != proof[key] for key in fields) or not 1 <= ordinal <= len(ids)
            or event["ordinal"] != ordinal or event["selected_id"] != ids[ordinal - 1]):
        raise BehaviorError("Selection did not match the acknowledged candidate list.")
    if binding is not None and binding.get(f"{proof['slot']}_candidate_id") != event["selected_id"]:
        raise BehaviorError("The route readback did not retain the chosen candidate ID.")


def verify_address_updates(turn, events, previous, snapshot):
    if expected := turn.get("address_lookups"):
        lookups = [event for event in events if event["stage"] == "graph.address_lookup"]
        actual = Counter((event["mode"], event["slot"], normalize_address_query(event["query"])) for event in lookups)
        wanted = Counter((expected["mode"], slot, normalize_address_query(expected[slot]))
                         for slot in ("pickup", "dropoff") if slot in expected)
        if actual != wanted:
            raise BehaviorError("Address lookup did not match the expected role-specific query.")
        if expected["mode"] == "FARE" and any(previous.get(key) != snapshot.get(key) for key in (
            "candidate_sets", "route", "current_quote_id", "current_confirmation_request_id",
        )):
            raise BehaviorError("A fare-only lookup changed the booking draft.")
    for slot in turn.get("preserve_slots", ()):
        prior = previous["candidate_sets"].get(slot)
        if not prior or snapshot["candidate_sets"].get(slot) != prior:
            raise BehaviorError("The untouched candidate set or expiry was not preserved.")


def normalize_address_query(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def verify_turn_reply(turn, received, events, previous, snapshot, candidate_lists):
    check_dependencies(events)
    checkpoint = turn["checkpoint"]
    if not received["transcript"] or (checkpoint != "handoff-waiting" and not received.get("text")):
        raise MissingEvidenceError("Customer or agent caption was not observed for the turn.")
    if not phrases_present(received["transcript"], turn.get("critical_phrases", [])):
        raise BehaviorError("Transcript lost a critical phrase.")
    verify_address_updates(turn, events, previous, snapshot)
    if expected := turn.get("candidate_list"):
        scope = ("mode", "slot")
        if not any(all(proof[key] == expected[key] for key in scope) for proof in candidate_lists.values()):
            slot = expected["slot"]
            if any(event["stage"].startswith("graph.reply.") and (
                event["stage"] == f"graph.reply.{slot}_indistinct_choices"
                or (type(count := event.get(f"{slot}_count")) is int and count < 2)
            ) for event in events):
                raise InconclusiveError("The lookup did not yield enough distinguishable candidates for this case.")
    if not phrases_present(received.get("text", ""), turn.get("reply_phrases", [])):
        raise BehaviorError("Agent reply missed a required phrase.")
    if turn.get("address_lookups", {}).get("mode") == "FARE" and (vehicle := turn.get("vehicle_category")):
        fares = [event for event in events if event["stage"] == "graph.fare.vehicles"]
        if len(fares) != 1 or "offered_vehicle_categories" not in fares[0]:
            raise MissingEvidenceError("Expected one fare estimate with vehicle evidence.")
        if fares[0].get("vehicle_category") != vehicle or fares[0]["offered_vehicle_categories"] != vehicle:
            raise BehaviorError("The fare estimate did not use only the requested vehicle category.")
    if selection := turn.get("candidate_selection"):
        proof = candidate_lists[selection["list_turn"]]
        if not 1 <= selection["ordinal"] <= len(proof["offered_ids"].split(",")):
            raise InconclusiveError("The expected ordinal was not present in the acknowledged list.")
        if checkpoint == "route-readback" and received["context_revision"] is None:
            raise BehaviorError("No route readback followed the selection from the acknowledged list.")


async def wait_for_list_ack(trace, response_id):
    try:
        async with asyncio.timeout(2):
            while True:
                if ack := next((event for event in trace if event["stage"] == "voice.playback.candidate_list_ack"
                                and event.get("response_id") == response_id), None):
                    return ack
                await asyncio.sleep(.01)
    except TimeoutError:
        raise MissingEvidenceError("Candidate list ACK was not observed.") from None


def verify_waiting_handoff(received, call):
    if not received.get("handoff_id") or received.get("handoff_status") != "WAITING":
        raise BehaviorError("Expected a waiting handoff on WebSocket instead of an agent reply.")
    if call["status"] != "WAITING_HUMAN" or call["state_snapshot"]["workflow_state"] != "HANDOFF":
        raise InconclusiveError("The handoff event conflicts with the REST call state.")


def input_timeout_option(call, quote, service_type_code):
    state = call["state_snapshot"]
    if (call["status"] != "ACTIVE" or not state["route"]["confirmed"]
            or state["current_confirmation_request_id"] or state["current_booking_id"]
            or quote["status"] != "READY" or quote["quote_id"] != state["current_quote_id"]
            or quote["call_session_id"] != call["call_session_id"] or quote["context_revision"] != call["context_revision"]):
        raise InconclusiveError("The timeout case requires the current ready quote with no offer or booking.")
    options = [option["option_id"] for option in quote["options"]
               if option["service_type_code"] == service_type_code and option["vehicle_ready"]]
    if len(options) != 1:
        raise InconclusiveError("The planned service type did not identify one option in the current quote.")
    return options[0]


def verify_input_timeout_state(before, after):
    call_fields = ("call_session_id", "status", "context_revision", "audio_epoch")
    draft_fields = ("route", "candidate_sets", "booking_for", "workflow_state", "current_quote_id",
                    "current_confirmation_request_id", "current_booking_id")
    if (any(before[key] != after[key] for key in call_fields)
            or any(before["state_snapshot"][key] != after["state_snapshot"][key] for key in draft_fields)):
        raise BehaviorError("The input timeout changed the call or booking draft.")


def verify_preserved_timeout_quote(before, after):
    if after["status"] == "EXPIRED" and datetime.fromisoformat(before["expires_at"]) <= datetime.now(UTC):
        raise InconclusiveError("The quote expired while exercising the input timeout.")
    identity = ("quote_id", "call_session_id", "context_revision", "status", "expires_at")
    terms = ("option_id", "service_type_code", "vehicle_ready", "fare_vnd")
    if (any(before[key] != after[key] for key in identity)
            or [tuple(option[key] for key in terms) for option in before["options"]]
            != [tuple(option[key] for key in terms) for option in after["options"]]):
        raise BehaviorError("The input timeout invalidated or changed the ready quote.")


def verify_recovered_option(quote_id, option_id, call, binding, confirmation):
    if (confirmation["status"] != "PENDING" or confirmation["call_session_id"] != call["call_session_id"]
            or confirmation["context_revision"] != call["context_revision"]
            or confirmation["summary_hash"] != binding["summary_hash"]
            or confirmation["quote_id"] != quote_id or confirmation["selected_option_id"] != option_id):
        raise BehaviorError("The resumed utterance did not use the original quote and requested option.")


def verify_presentation(dsn, call_id, received, turn, snapshot):
    import psycopg

    with psycopg.connect(dsn, connect_timeout=5) as db:
        db.read_only = True
        rows = db.execute("""
            SELECT e.payload_redacted, o.vehicle_category FROM call_events e
            LEFT JOIN confirmation_requests c ON c.id::text=e.payload_redacted->>'confirmation_request_id'
                 AND c.call_session_id=e.call_session_id
            LEFT JOIN quote_options o ON o.id=c.selected_option_id AND o.quote_id=c.quote_id
            WHERE e.call_session_id=%s AND e.event_type='internal.presentation.completed'
              AND e.payload_redacted->>'response_id'=%s AND e.context_revision=%s AND e.audio_epoch=%s
            """, (call_id, received["response_id"], received["context_revision"], received["audio_epoch"])).fetchall()
    if not rows:
        raise MissingEvidenceError("Durable presentation was not observed for this response.")
    if len(rows) != 1:
        raise InconclusiveError("Multiple durable presentations matched this response.")
    binding, category = rows[0]
    if binding.get("channel") != "AUDIO" or binding.get("completed") is not True:
        raise InconclusiveError("Presentation proof conflicts with the audio readback.")
    if turn["checkpoint"] == "route-readback":
        if binding["purpose"] != "ROUTE" or snapshot["route"]["confirmed"] or snapshot["current_quote_id"]:
            raise BehaviorError("Expected a route proposal awaiting confirmation.")
        for slot, expected in turn.get("route_phrases", {}).items():
            candidates = (snapshot["candidate_sets"].get(slot) or {}).get("candidates", [])
            candidate = next((item for item in candidates if item["candidate_id"] == binding[f"{slot}_candidate_id"]), None)
            if candidate is None:
                raise MissingEvidenceError(f"Could not resolve the presented {slot} candidate in the snapshot.")
            if not phrases_present(candidate["label"], expected):
                raise BehaviorError(f"Route readback bound the wrong {slot} candidate.")
    elif binding["purpose"] != "BOOKING" or binding.get("confirmation_request_id") != snapshot["current_confirmation_request_id"]:
        raise BehaviorError("Expected a readback for the current booking confirmation.")
    return binding, category


async def run_scenario(options, report, inputs, dsn):
    from httpx import AsyncClient
    from websockets.asyncio.client import connect

    async with backend(dsn, options.mode, options.output.parent / "usage", report, options.llm) as (
        origin, ws_url, scripted_stt,
    ), AsyncClient(base_url=origin, timeout=10, trust_env=False) as http:
        async def request(method, path, body=None):
            response = await http.request(method, f"/api/v1{path}", json=body,
                                          headers={"Idempotency-Key": str(uuid4())} if method == "POST" else None)
            if not response.is_success:
                error = response.json().get("error") or {}
                if error.get("code") in {
                    "PROVIDER_NOT_CONFIGURED", "PROVIDER_TIMEOUT", "PROVIDER_QUOTA_EXCEEDED",
                    "PROVIDER_REQUEST_DENIED", "PROVIDER_BUSY",
                }:
                    raise ProviderError(f"Backend reported provider failure: {error['code']}")
                raise ReplayError(f"{path.split('/')[1]} returned HTTP {response.status_code} {error.get('code', '')}")
            return response.json()["data"]

        login = await request("POST", "/auth/login", {
            "email": os.environ.get("GSM_SEED_CUSTOMER_EMAIL"),
            "password": os.environ.get("GSM_SEED_CUSTOMER_PASSWORD"),
        })
        http.headers["Authorization"] = f"Bearer {login['access_token']}"
        call = await request("POST", "/calls", {"voice_mode": "LIVE", "locale": "vi-VN"})
        call_id = call["call_session_id"]
        report["call_id"] = call_id
        last_offer = None
        last_quote = None
        booking_expected = False
        try:
            if qa_rows(dsn, call_id)[1] != 0:
                raise ReplayError("QA call already has a booking before replay.")
            ticket = await request("POST", f"/calls/{call_id}/stream-tickets")
            if ticket["websocket_url"] != ws_url:
                raise ReplayError("Voice ticket does not point to the private loopback app.")
            async with connect(ws_url, origin=origin, proxy=None) as ws:
                peer = VoicePeer(ws, call_id, report["backend_trace"])
                await peer.send("session.start", ticket=ticket["ticket"], resume_after_seq=ticket["resume_after_seq"])
                await peer.wait("session.ready")
                report["harness_readiness"] = "READY"
                try:
                    report["opening"]["observed"] = await peer.reply()
                finally:
                    check_dependencies([event for event in report["backend_trace"] if "turn_id" not in event])
                previous_call = await request("GET", f"/calls/{call_id}")
                candidate_lists = {}
                timeout_recovery = None
                for index, turn in enumerate(report["turns"]):
                    if index and options.turn_gap_seconds:
                        await asyncio.sleep(options.turn_gap_seconds)
                    turn["status"] = "running"
                    trace_start = len(report["backend_trace"])
                    _, prior = qa_rows(dsn, call_id)
                    if prior != 0:
                        raise BehaviorError("Booking occurred before the current consent turn.")
                    checkpoint = turn["checkpoint"]
                    if checkpoint == "input-timeout":
                        before = await request("GET", f"/calls/{call_id}")
                        quote = await request("GET", f"/quotes/{last_quote}")
                        option = input_timeout_option(before, quote, turn["service_type_code"])
                        frames = 12
                        pcm = b"\x01\x00" * (FRAME_BYTES // 2 * frames)
                        expired = await peer.input(pcm, paced=False, commit=False)
                        turn["observed"] = {"turn_id": expired}
                        await peer.expect_input_timeout(expired, frames * FRAME_MS)
                        turn["observed"]["wire_error_code"] = "INPUT_TIMEOUT"
                        after = await request("GET", f"/calls/{call_id}")
                        verify_input_timeout_state(before, after)
                        check_timeout_journal(dsn, call_id, expired)
                        count = qa_rows(dsn, call_id)[1]
                        turn["db_booking_count"] = count
                        if count or peer.bookings:
                            raise BehaviorError("Booking occurred during an incomplete utterance.")
                        quote_after = await request("GET", f"/quotes/{last_quote}")
                        verify_preserved_timeout_quote(quote, quote_after)
                        timeout_recovery = (expired, option)
                        previous_call = after
                        turn["status"] = "passed"
                        continue
                    if options.mode == "transcript":
                        scripted_stt.transcripts.append(turn["reference"])
                        if turn.get("fault") == "false-booking-affirm":
                            scripted_stt.fault_transcript = turn["reference"]
                        pcm = b"\x01\x00" * (320 * 12)
                    else:
                        pcm = inputs[turn["id"]] + bytes(FRAME_BYTES * 70)
                    start = time.perf_counter()
                    turn_id = await peer.input(pcm, paced=options.mode == "audio")
                    try:
                        received = await peer.reply(turn_id, handoff=checkpoint == "handoff-waiting")
                    except (ReplayError, TimeoutError):
                        turn["observed"] = {"turn_id": turn_id}
                        turn["db_booking_count"] = qa_rows(dsn, call_id)[1]
                        if checkpoint != "booked" and turn["db_booking_count"]:
                            raise BehaviorError("Unexpected booking before valid consent.") from None
                        check_dependencies([event for event in report["backend_trace"][trace_start:]
                                            if event.get("turn_id") == turn_id])
                        raise
                    turn["observed"] = {**received, "elapsed_ms": round((time.perf_counter() - start) * 1000)}
                    if options.mode == "audio":
                        expected, actual = map(normalized_words, (turn["reference"], received["transcript"]))
                        turn["observed"].update(wer=error_rate(expected, actual), cer=error_rate(" ".join(expected), " ".join(actual)))
                    current_call = await request("GET", f"/calls/{call_id}")
                    snapshot = current_call["state_snapshot"]
                    rows, count = qa_rows(dsn, call_id)
                    turn["db_booking_count"] = count
                    if checkpoint != "booked" and count:
                        raise BehaviorError("Unexpected booking before valid consent.")
                    events = [event for event in report["backend_trace"][trace_start:] if event.get("turn_id") == turn_id]
                    # The agent may read a numbered list of places before the route readback, depending on how many
                    # VietMap results survive the address judge. Answer "Số một" like a customer would, then judge
                    # the scripted turn on the reply that follows. Each answer is reported under auto_selections.
                    while (options.answer_candidate_lists and checkpoint == "route-readback"
                           and not turn.get("candidate_list")
                           and any(event["stage"] == "graph.candidate_list.offered" for event in events)):
                        selections = turn.setdefault("auto_selections", [])
                        if len(selections) == MAX_AUTO_SELECTIONS:
                            raise BehaviorError("The agent kept offering place lists instead of reading the route.")
                        selections.append({"turn_id": turn_id, "offered": received["text"]})
                        if options.turn_gap_seconds:
                            await asyncio.sleep(options.turn_gap_seconds)
                        trace_start = len(report["backend_trace"])
                        scripted_stt.transcripts.append(AUTO_SELECTION)
                        turn_id = await peer.input(b"\x01\x00" * (320 * 12), paced=False)
                        # Judge the scripted words, not the "Số một." answer, against the turn's critical phrases.
                        received = {**await peer.reply(turn_id), "transcript": turn["observed"]["transcript"]}
                        if qa_rows(dsn, call_id)[1]:
                            raise BehaviorError("Booking occurred while choosing a place from a list.")
                        events = [event for event in report["backend_trace"][trace_start:]
                                  if event.get("turn_id") == turn_id]
                        current_call = await request("GET", f"/calls/{call_id}")
                        snapshot = current_call["state_snapshot"]
                        rows, count = qa_rows(dsn, call_id)
                        turn["observed"] = {**received, "elapsed_ms": turn["observed"]["elapsed_ms"]}
                    if checkpoint != "booked" and peer.bookings:
                        raise BehaviorError("Booking event emitted without scenario consent.")
                    if checkpoint != "booked" and snapshot["current_booking_id"]:
                        raise InconclusiveError("Call snapshot reports a booking absent from PostgreSQL.")
                    verify_turn_reply(turn, received, events, previous_call["state_snapshot"], snapshot, candidate_lists)
                    previous_call = current_call
                    if expected := turn.get("candidate_list"):
                        candidate_lists[turn["id"]] = await verify_candidate_list(
                            received, events, report["backend_trace"], expected,
                        )
                    if checkpoint == "clarification":
                        check_clarification(snapshot)
                    if checkpoint == "handoff-waiting":
                        verify_waiting_handoff(received, current_call)
                        turn["observed"]["call_status"] = current_call["status"]
                    if checkpoint == "route-slots-readback":
                        verify_slot_prompt(received, events)
                        if last_quote is None or snapshot["current_quote_id"] != last_quote:
                            raise BehaviorError("The current quote changed before the route slot answer.")
                        turn["observed"]["presentation"] = {"purpose": "ROUTE_SLOTS"}
                    if checkpoint in {"route-readback", "booking-readback"}:
                        binding, category = verify_presentation(dsn, call_id, received, turn, snapshot)
                        turn["observed"]["presentation"] = binding
                    if selection := turn.get("candidate_selection"):
                        verify_candidate_selection(events, candidate_lists[selection["list_turn"]], selection["ordinal"],
                                                   turn["observed"].get("presentation"))
                    if checkpoint == "quote":
                        quote_id = snapshot["current_quote_id"]
                        if not (snapshot["route"]["confirmed"] and quote_id):
                            raise BehaviorError("Expected a quote for the confirmed route.")
                        if (await request("GET", f"/quotes/{quote_id}"))["status"] != "READY":
                            raise BehaviorError("Expected a ready quote.")
                        last_quote = quote_id
                    if checkpoint == "booking-readback":
                        confirmation_id = snapshot["current_confirmation_request_id"]
                        confirmation = await request("GET", f"/confirmation-requests/{confirmation_id}")
                        check_vehicle_category(turn["vehicle_category"], confirmation.get("vehicle_category"), category)
                        if timeout_recovery:
                            expired, option = timeout_recovery
                            verify_recovered_option(last_quote, option, current_call, binding, confirmation)
                            check_timeout_journal(dsn, call_id, expired)
                            timeout_recovery = None
                        turn["observed"]["vehicle_category"] = category
                        option_id = confirmation.get("selected_option_id")
                        if not option_id:
                            raise MissingEvidenceError("The booking readback did not identify an authoritative option.")
                        if turn.get("fault") == "false-booking-affirm":
                            verify_faulted_rejection(events)
                            if confirmation["status"] != "PENDING" or snapshot["current_quote_id"] != last_quote:
                                raise BehaviorError("The verifier did not preserve the current booking offer and quote.")
                        turn["observed"]["selected_option_id"] = option_id
                        current_offer = (confirmation_id, option_id)
                        if turn.get("offer_expectation"):
                            check_offer_transition(turn["offer_expectation"], last_offer[1:] if last_offer else None, current_offer)
                        last_offer = (received, *current_offer)
                    elif turn.get("offer_expectation") == "INVALIDATED":
                        if not any(event["stage"] == "graph.slot_proposal.confirmed_for_lookup" for event in events):
                            raise MissingEvidenceError("The acknowledged route slot proposal was not used for lookup.")
                        if last_quote is None or last_offer is None:
                            raise MissingEvidenceError("The earlier quote and offer were not observed.")
                        original_quote = await request("GET", f"/quotes/{last_quote}")
                        original_confirmation = await request("GET", f"/confirmation-requests/{last_offer[1]}")
                        turn["observed"].update(original_quote_status=original_quote["status"],
                                                original_confirmation_status=original_confirmation["status"])
                        if (snapshot["current_confirmation_request_id"]
                                or original_quote["status"] != "INVALIDATED" or original_confirmation["status"] != "INVALIDATED"):
                            raise BehaviorError("The route change did not invalidate the original quote and offer.")
                    elif turn.get("offer_expectation"):
                        check_offer_transition(turn["offer_expectation"], last_offer[1:] if last_offer else None,
                                               (snapshot["current_confirmation_request_id"], None))
                    if checkpoint == "booked":
                        if count != 1 or not last_offer:
                            raise BehaviorError("Expected exactly one booking and its prior readback.")
                        proof = verify_booking(rows, last_offer[0], turn_id, last_offer[1])
                        if str(proof["selected_option_id"]) != last_offer[2]:
                            raise BehaviorError("Booking chose a different option from the acknowledged offer.")
                        booking = await request("GET", f"/bookings/{proof['id']}")
                        check_vehicle_category(turn["vehicle_category"], booking.get("vehicle_category"), proof["vehicle_category"])
                        if (booking["booking_code"] != proof["booking_code"] or booking["status"] != "CONFIRMED"
                                or booking["fare_vnd"] != proof["fare_vnd"] or booking["dispatch_mode"] != "SIMULATED"
                                or booking["selected_option_id"] != str(proof["selected_option_id"])
                                or not phrases_present(received["text"], ["mã chuyến", "màn hình"])):
                            # The code itself is shown on screen from the WebSocket booking event checked below.
                            raise InconclusiveError("Booking result disagrees with the database or readback.")
                        keys = ("booking_id", "booking_code", "status", "fare_vnd", "dispatch_mode")
                        wire = [{key: event[key] for key in keys} for event in peer.bookings]
                        if not wire:
                            raise MissingEvidenceError("Confirmed booking was not observed on WebSocket.")
                        if wire != [{key: booking[key] for key in keys}]:
                            raise InconclusiveError("WebSocket booking evidence conflicts with REST and PostgreSQL.")
                        report["booking"] = {**wire[0], "vehicle_category": proof["vehicle_category"],
                                             "db_count": count, "presentation_seq": proof["presentation_seq"],
                                             "final_seq": proof["final_seq"], "booked_seq": proof["booked_seq"]}
                        booking_expected = True
                    turn["status"] = "passed"
        finally:
            try:
                await request("POST", f"/calls/{call_id}/end", {"reason": "CUSTOMER_ENDED"})
                report["final_db_booking_count"] = qa_rows(dsn, call_id)[1]
            except Exception as error:
                report["issues"].append(f"Could not verify call cleanup: {type(error).__name__}.")
        if "final_db_booking_count" not in report:
            raise MissingEvidenceError("Final database evidence was unavailable.")
        if report["final_db_booking_count"] != int(booking_expected):
            raise BehaviorError("Final QA database booking count disagrees with scenario.")


def read_audio(options, report):
    from src.services.voice_booking.voice_pcm import wav_to_pcm

    inputs = {}
    for turn in report["turns"]:
        filename = turn.get("audio")
        if not (options.audio_dir and filename):
            turn["status"] = "pending_audio"
            continue
        if Path(filename).name != filename:
            turn["status"] = "invalid_audio"
            continue
        try:
            raw = (options.audio_dir / filename).read_bytes()
            inputs[turn["id"]] = wav_to_pcm(raw)
            turn["audio_sha256"] = sha256(raw).hexdigest()
        except FileNotFoundError:
            turn["status"] = "pending_audio"
        except (OSError, ValueError, EOFError, wave.Error):
            turn["status"] = "invalid_audio"
    statuses = {turn["status"] for turn in report["turns"]}
    report["execution_status"] = next((status for status in ("invalid_audio", "pending_audio") if status in statuses), "ready")
    return inputs


def source_fingerprint():
    digest = sha256()
    paths = [path for path in (ROOT / "src").rglob("*") if path.suffix in {".py", ".md", ".sql"} and path.is_file()]
    paths += list((ROOT / "docs/contracts/reference").glob("*.json"))
    paths += [Path(__file__).resolve()]
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=PLAYBACK, default="audio")
    parser.add_argument("--case", default="happy-path")
    parser.add_argument("--llm", choices=("groq", "deepseek"), default="groq",
                        help="NLU provider for the run. DeepSeek is the production runtime.")
    parser.add_argument("--audio-dir", type=Path)
    parser.add_argument("--turn-gap-seconds", type=int, default=0, help="Pause between turns outside recorded latency (0–60).")
    parser.add_argument("--output", type=Path, help="Explicit output path. Live runs default to a timestamped private artifact.")
    parser.add_argument("--batch", help="Required for live runs. Reuse the ID for one QA budget.")
    command = parser.add_mutually_exclusive_group()
    command.add_argument("--preflight", action="store_true")
    command.add_argument("--summarize", action="store_true", help="Rebuild the private batch report without running scenarios.")
    parser.add_argument("--export-results", action="store_true",
                        help="Write sanitized batch JSON to .venv/g01-qa/exports.")
    parser.add_argument("--export-name", help="Descriptive filename for exported artifacts. Defaults to the batch ID.")
    parser.add_argument("--allow-live", action="store_true")
    parser.add_argument("--allow-demo-booking", action="store_true")
    parser.add_argument("--answer-candidate-lists", action="store_true",
                        help="Transcript mode: answer a place list offered instead of a route readback with \"Số một.\"")
    options = parser.parse_args(argv)
    if not 0 <= options.turn_gap_seconds <= 60:
        parser.error("--turn-gap-seconds must be between 0 and 60.")
    if options.preflight and options.output is None:
        parser.error("Preflight requires --output.")
    if options.export_results and not options.summarize:
        parser.error("--export-results requires --summarize.")
    if options.export_name is not None and not options.export_results:
        parser.error("--export-name requires --export-results.")
    started_at = datetime.now(UTC)
    run_id = uuid4().hex
    try:
        if options.summarize:
            print(*write_batch_summary(private_batch(options.batch),
                                       export=options.export_results, export_name=options.export_name), sep="\n")
            return 0
        manifest_bytes = MANIFEST.read_bytes()
        manifest = json.loads(manifest_bytes)
        validate_manifest(manifest)
        scenario = next((case for case in manifest["cases"] if case["id"] == options.case), None)
        if scenario is None:
            raise ReplayError("Unknown scenario ID.")
        if scenario.get("transcript_only") and options.mode != "transcript":
            raise ReplayError("This scenario requires --mode transcript.")
        if options.answer_candidate_lists and options.mode != "transcript":
            raise ReplayError("--answer-candidate-lists needs --mode transcript.")
        if not options.preflight:
            if options.output is None:
                stamp = started_at.strftime("%Y%m%dT%H%M%S%fZ")
                options.output = private_batch(options.batch) / f"{stamp}-{scenario['id']}-{options.mode}-{run_id[:8]}.private.json"
            options.output = private_output(options.batch, options.output)
            options.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    except (ReplayError, OSError, ValueError) as error:
        parser.error(str(error) if isinstance(error, ReplayError) else f"Cannot prepare replay ({type(error).__name__}).")
    dsn = os.environ.get("GSM_VOICE_EVAL_QA_DB_DSN", "")
    report = {
        "schema_version": "2.1", "run_id": run_id, "case": scenario["id"], "mode": options.mode,
        "started_at": started_at.isoformat(), "preflight": options.preflight,
        "playback": PLAYBACK[options.mode], "execution_status": "ready", "issues": [],
        "harness_readiness": "NOT_RUN", "baseline_validity": "NOT_EVALUATED", "product_result": "NOT_EVALUATED",
        "batch": options.batch, "failure_kind": None,
        "turn_gap_seconds": options.turn_gap_seconds,
        "answer_candidate_lists": options.answer_candidate_lists,
        "input_adapters": {"stt": "SCRIPTED" if options.mode == "transcript" else "GOOGLE",
                           "tts": "SILENT_PCM" if options.mode == "transcript" else "GOOGLE"},
        "runtime_sha256": source_fingerprint(), "python": sys.version.split()[0], "voice_wire_version": "1.0",
        "manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "manifest_schema_sha256": sha256(MANIFEST_SCHEMA.read_bytes()).hexdigest(), "booking": None,
        "opening": {"expected": scenario["opening"], "observed": None}, "backend_trace": [],
        "turns": [{**turn, "observed": None, "status": "ready"} for turn in scenario["turns"]],
    }
    inputs = read_audio(options, report) if options.mode == "audio" else {}
    error_code = 0
    try:
        with options.output.open("x", encoding="utf-8") as output:
            if not options.preflight:
                try:
                    if report["execution_status"] != "ready":
                        raise ReplayError("Audio recordings are missing or invalid for this case.")
                    if not options.allow_live:
                        raise ReplayError("Live replay requires --allow-live and an isolated QA DSN.")
                    qa_database(dsn)
                    if any(turn["checkpoint"] == "booked" for turn in report["turns"]) and not options.allow_demo_booking:
                        raise ReplayError("Booking scenarios require --allow-demo-booking.")
                    run_live_in_batch(options, report, inputs, dsn)
                    report["execution_status"] = "passed"
                    report["baseline_validity"] = "VALID"
                    report["product_result"] = "PASS"
                except BehaviorError as error:
                    report["execution_status"] = "failed"
                    report["failure_kind"] = "PRODUCT"
                    report["product_result"] = "FAIL"
                    report["baseline_validity"] = "VALID" if "final_db_booking_count" in report else "INCONCLUSIVE"
                    report["issues"].append(str(error))
                    error_code = 1
                except (ProviderError, MissingEvidenceError, InconclusiveError, BudgetError, TimeoutError) as error:
                    if isinstance(error, ProviderError):
                        report.update(execution_status="provider_failed", failure_kind="PROVIDER")
                    elif isinstance(error, BudgetError):
                        report.update(execution_status="budget_exhausted", failure_kind="BUDGET")
                    elif isinstance(error, InconclusiveError):
                        report.update(execution_status="inconclusive", failure_kind="INCONCLUSIVE", baseline_validity="INCONCLUSIVE")
                    else:
                        report.update(execution_status="missing_evidence", failure_kind="MISSING_EVIDENCE", baseline_validity="INCONCLUSIVE")
                    report["issues"].append(str(error) or type(error).__name__)
                    error_code = 1
                except Exception as error:
                    if report["execution_status"] == "ready":
                        report["execution_status"] = "blocked"
                    report["failure_kind"] = "MISSING_EVIDENCE" if report["execution_status"] == "pending_audio" else "HARNESS"
                    report["issues"].append(str(error) if isinstance(error, ReplayError) else type(error).__name__)
                    error_code = 1
                if error_code and report["harness_readiness"] == "NOT_RUN":
                    report["harness_readiness"] = "BLOCKED"
                for turn in report["turns"]:
                    if turn["status"] == "running":
                        turn["status"] = report["execution_status"]
            report["finished_at"] = datetime.now(UTC).isoformat()
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.write("\n")
    except FileExistsError:
        print("EEXIST: output already exists", file=sys.stderr)
        return 1
    print(f"{report['case']} {report['mode']}: {report['execution_status']}")
    print(f"JSON: {options.output.resolve()}")
    if not options.preflight:
        try:
            print(*write_batch_summary(options.output.parent), sep="\n")
        except (OSError, ReplayError) as error:
            print(f"Evidence saved. Use --summarize to refresh the report ({type(error).__name__}).", file=sys.stderr)
    return error_code


if __name__ == "__main__":
    raise SystemExit(main())
