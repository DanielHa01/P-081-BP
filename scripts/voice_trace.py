"""Read the opt-in GSM voice trace from a local log file."""

import argparse
import json
import math
import re
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

LINE = re.compile(r"^(?:INFO:\s+)?GSM_VOICE_TRACE (\{.*\})$")
STAGE = re.compile(r"(?:voice|google|groq|graph)\.[A-Za-z0-9_.]{1,96}")
IDS = ("call_id", "turn_id", "response_id")
METRICS = (
    "elapsed_ms", "wait_ms", "queue_ms", "audio_epoch", "revision", "ok", "audio", "queued", "overlap",
    "two_wheeler", "frame_count", "last_chunk_index", "wire_finished", "client_requested", "accepted", "has_pickup",
    "has_dropoff", "choice_requested", "has_proposal", "pickup_count", "dropoff_count", "offered_count", "match_count",
    "option_count", "repeated", "has_reply", "handoff", "playback_ack", "requested", "eligible", "matching_intent",
    "changed_vehicle",
)


def parse(line):
    """Accept only the emitted timing format and fields used by the viewer."""
    match = LINE.fullmatch(line.rstrip("\r\n"))
    if not match:
        return None
    try:
        data = json.loads(match[1])
        stage, millis = data["stage"], data["at_unix_ms"]
        if not isinstance(stage, str) or not STAGE.fullmatch(stage) or type(millis) is not int:
            return None
        stamp = datetime.fromtimestamp(millis / 1000, UTC).astimezone()
        ids = {key: str(UUID(data[key])) for key in IDS if key in data}
    except (KeyError, TypeError, AttributeError, ValueError, OSError, OverflowError):
        return None
    metrics = {key: data[key] for key in METRICS if key in data and (
        type(data[key]) in (bool, int) or type(data[key]) is float and math.isfinite(data[key])
    )}
    return stage, millis, stamp, ids, metrics


class Timeline:
    def __init__(self):
        self.endpoints = {}
        self.submissions = {}
        self.wire_finished = {}
        self.tools = defaultdict(Counter)

    def observe(self, stage, millis, ids, metrics):
        call, turn, response = (ids.get(key) for key in IDS)
        turn_key = (call, turn)
        response_key = (call, response)
        if turn and stage.startswith("voice.endpoint."):
            self.endpoints[turn_key] = millis
        if turn and stage == "voice.turn.submitted":
            self.submissions[turn_key] = millis
        if turn and stage.startswith("graph.tool."):
            self.tools[turn_key][stage.removeprefix("graph.tool.")] += 1
        if turn and stage == "voice.graph":
            calls = self.tools.pop(turn_key, Counter())
            metrics.update(tool_calls=calls.total(), search_address_calls=calls["search_address"])
        if turn and stage == "voice.first_chunk":
            source = self.endpoints.pop(turn_key, None)
            submitted = self.submissions.pop(turn_key, None)
            if source is not None and source <= millis:
                metrics["endpoint_to_first_chunk_ms"] = millis - source
            if submitted is not None and submitted <= millis:
                metrics["submitted_to_first_chunk_ms"] = millis - submitted
        if response and stage == "voice.response.finished":
            self.wire_finished[response_key] = millis
        if response and stage == "voice.playback.ack":
            finished = self.wire_finished.pop(response_key, None)
            if finished is not None and finished <= millis:
                metrics["wire_finished_to_ack_ms"] = millis - finished
        if response and stage.startswith("voice.cancel."):
            self.wire_finished.pop(response_key, None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, help="Backend log (defaults to the newest trace-profile log)")
    parser.add_argument("--call", help="Only show this call UUID or its prefix")
    parser.add_argument("--follow", action="store_true", help="Keep reading new events until Ctrl+C")
    args = parser.parse_args()
    if args.call and not re.fullmatch(r"[0-9a-fA-F-]{1,36}", args.call):
        parser.error("--call needs a UUID or prefix from the trace")
    if args.log is None:
        trace_dir = Path(".venv/voice-turn-trace")
        original_log = trace_dir / "backend.err.log"
        existing_logs = [log for log in (original_log, *trace_dir.glob("backend-cap-*.err.log")) if log.is_file()]
        args.log = max(existing_logs, key=lambda log: log.stat().st_mtime_ns, default=original_log)
    timeline = Timeline()
    found = False
    try:
        with args.log.open(encoding="utf-8", errors="replace") as stream:
            while True:
                line = stream.readline()
                if not line:
                    if not args.follow:
                        break
                    if not found:
                        print("Waiting for matching voice trace events. Ctrl+C to stop.", flush=True)
                        found = True
                    time.sleep(0.2)
                    continue
                record = parse(line)
                if not record:
                    continue
                stage, millis, stamp, ids, metrics = record
                if args.call and not ids.get("call_id", "").startswith(args.call.lower()):
                    continue
                timeline.observe(stage, millis, ids, metrics)
                refs = " ".join(f"{key[:-3]}={ids[key][:8]}" for key in IDS if key in ids)
                fields = " ".join(f"{name}={value}" for name, value in metrics.items())
                label = stamp.strftime("%H:%M:%S.%f")[:-3]
                print(" ".join(part for part in (label, refs, stage, fields) if part), flush=True)
                found = True
    except KeyboardInterrupt:
        return
    except OSError:
        parser.exit(2, "Cannot read the local trace file. Check --log and the backend launcher.\n")
    if not found:
        print("No matching voice trace events. This log must come from a backend started with GSM_VOICE_TRACE=1.")


if __name__ == "__main__":
    main()
