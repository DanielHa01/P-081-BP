"""Build the GSM-08 voice evaluation JSON from recorded evidence or a new replay."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
from math import ceil
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker, ValidationError

from eval.voice import voice_replay as replay
from eval.voice.reporting.view import summarize_metrics, turn_summary

CASE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
SHA256 = re.compile(r"[a-f0-9]{64}")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*(?:/[A-Za-z0-9][A-Za-z0-9_.:-]*)*")
GROUP_FIELDS = ("mode", "runtime_sha256", "manifest_sha256", "manifest_schema_sha256")
ROW_FIELDS = (*GROUP_FIELDS, "case", "started_at", "started_at_source", "execution_status",
              "baseline_validity", "product_result", "failure_kind", "final_db_booking_count")
MATCH_FIELDS = ("case", "mode", "started_at", "runtime_sha256", "product_result", "failure_kind")
TRACE_FIELDS = ("playback", "turns", "session_events", "unassigned_events", "booking_proof")
PRD = "docs/product/GSM08_PRD.html"
SCHEMA_PATH = Path(__file__).with_suffix(".schema.json")


def label(value):
    return value if isinstance(value, str) and len(value) <= 128 and LABEL.fullmatch(value) else None


def provider_profile(report):
    profile = report.get("profile") or {}
    stt = profile.get("stt") or {}
    return {
        "llm": {"provider": "groq", "model": label(profile.get("llm"))} if profile.get("llm") else None,
        "map": label(profile.get("map")),
        "stt": {"provider": "google", "model": label(stt.get("model")), "region": label(stt.get("region"))}
        if stt else ({"provider": "scripted"} if report["mode"] == "transcript" else None),
        "tts": {"provider": "google", "voice": label(profile.get("tts"))}
        if profile.get("tts") else ({"provider": "silent_pcm"} if report["mode"] == "transcript" else None),
    }


def private_trace(report, row, include_transcripts):
    trace = replay.shareable_trace(report, row)
    source_turns = {turn["id"]: turn for turn in report.get("turns", [])}
    for turn in trace["turns"]:
        original = source_turns[turn["id"]]
        audio_hash = original.get("audio_sha256")
        if isinstance(audio_hash, str) and SHA256.fullmatch(audio_hash):
            turn["audio_sha256"] = audio_hash
        observation = original.get("observed") or {}
        observed = observation.get("transcript")
        reference = original.get("reference")
        if include_transcripts:
            turn["transcript"] = {key: value for key, value in {
                "customer_reference": reference, "customer_observed": observed, "agent_reply": observation.get("text"),
            }.items() if isinstance(value, str)}
        if row["mode"] != "audio" or not isinstance(observed, str) or not isinstance(reference, str):
            continue
        expected, actual = map(replay.normalized_words, (reference, observed))
        turn["observed"].update(word_errors=replay.edit_count(expected, actual), reference_words=len(expected))
        expected_text, actual_text = " ".join(expected), " ".join(actual)
        turn["observed"].update(character_errors=replay.edit_count(expected_text, actual_text),
                                reference_characters=len(expected_text))
    return trace


def read_batch(batch, include_transcripts=False):
    # Fail outright when the directory is unreadable. A partial provider run is different from an ACL failure.
    files = sorted(batch.iterdir())
    rows = []
    unreadable = 0
    for path in files:
        if path.suffix != ".json" or path.name in {"report.json", replay.PROVIDER_LIMITS_FILENAME}:
            continue
        if not path.is_file() or path.resolve() != path:
            continue
        try:
            artifact = load_json(path)
        except (OSError, ValueError):
            unreadable += 1
            continue
        if (artifact.get("batch") != batch.name or artifact.get("preflight") or not artifact.get("run_id")
                or artifact.get("harness_readiness") == "NOT_RUN" or not artifact.get("case")):
            continue
        row = {field: artifact.get(field) for field in ROW_FIELDS}
        timestamp, row["started_at_source"] = replay.artifact_time(path, artifact)
        row["started_at"] = timestamp.isoformat()
        row["provider_profile"] = provider_profile(artifact)
        if include_transcripts:
            row["trace_file"] = path.name
        rows.append((timestamp, path.name, row, private_trace(artifact, row, include_transcripts)))
    rows.sort(key=lambda item: item[:2])
    return [item[2] for item in rows], [item[3] for item in rows], unreadable


def rate(numerator, denominator, method, reason):
    return {"status": "measured" if denominator else "not_measured",
            "value": round(numerator / denominator, 6) if denominator else None,
            "unit": "ratio", "numerator": numerator, "denominator": denominator, "method": method,
            "reason": None if denominator else reason}


def latency(samples, method):
    ordered = sorted(value for _, value in samples)
    size = len(ordered)
    return {"status": "measured" if size else "not_measured", "unit": "ms", "sample_size": size,
            "value": {"p50": ordered[ceil(size * 0.50) - 1], "p95": ordered[ceil(size * 0.95) - 1]}
            if size else None, "method": method + " Percentiles use nearest rank.",
            "reason": None if size else "missing_timing_evidence", "evidence_refs": [ref for ref, _ in samples]}


def turn_timing(turn):
    submitted = next((e["offset_ms"] for e in turn.get("events", [])
                      if e["stage"] == "voice.turn.submitted" and "offset_ms" in e), None)
    first_chunk = next((e["offset_ms"] for e in turn.get("events", [])
                        if e["stage"] == "voice.first_chunk" and "offset_ms" in e), None)
    return first_chunk - submitted if submitted is not None and first_chunk is not None and first_chunk >= submitted else None


def audio_input_fingerprint(turns):
    inputs = [(turn["id"], turn.get("audio_sha256")) for turn in turns]
    if not inputs or any(not isinstance(digest, str) or not SHA256.fullmatch(digest) for _, digest in inputs):
        return None
    return sha256(json.dumps(inputs, separators=(",", ":")).encode()).hexdigest()


def summarize_group(cases, expected, mode):
    planned = {case for case, planned_mode in expected if planned_mode == mode}
    cases = [row for row in cases if not expected or row["case"] in planned]
    latest = {case["case"]: case for case in cases}
    audio_inputs = defaultdict(set)
    for case in cases:
        if digest := case["audio_input_sha256"]:
            audio_inputs[case["case"]].add(digest)
    input_conflicts = {case for case, digests in audio_inputs.items() if len(digests) > 1}
    selected = [row for case, row in latest.items() if case not in input_conflicts]
    scored = [row for row in selected if row["product_result"] in {"PASS", "FAIL"}
              and row["baseline_validity"] == "VALID"]
    turns = [({"attempt_id": row["run_id"], "turn_id": turn["id"]}, turn)
             for row in selected for turn in row.get("turns", [])]
    booking = [row for row in scored if any(turn["checkpoint"] == "booked" for turn in row.get("turns", []))]
    events = [(ref, event) for ref, turn in turns for event in turn.get("events", [])]
    provider_failed = sum(row["failure_kind"] == "PROVIDER" for row in cases)
    sample = {"planned": len(planned) if expected else None, "attempts": len(cases), "attempted_cases": len(latest),
              "scored": len(scored), "scored_run_ids": [row["run_id"] for row in scored],
              "not_evaluated": len(latest) - len(scored), "provider_failed_attempts": provider_failed,
              "missing_cases": sorted(planned - latest.keys()), "input_conflicts": sorted(input_conflicts)}
    metrics = {
        "scenario_pass_rate": rate(sum(row["product_result"] == "PASS" for row in scored), len(scored),
                                   "Valid PASS / scored cases, latest attempt per case.", "no_scored_cases"),
        "booking_task_success_rate": rate(
            sum(row["product_result"] == "PASS" and row["final_db_booking_count"] == 1 for row in booking),
            len(booking), "Verified successful booking / scored cases with a booked checkpoint.", "no_scored_booking_cases"),
        "provider_failure_rate": rate(provider_failed, len(cases), "Provider failures / execution attempts.", "no_attempts"),
        "stt_call_latency_ms": latency(
            [({**ref, "sequence": e["sequence"]}, e["elapsed_ms"])
             for ref, e in events if mode == "audio" and e["stage"] == "google.stt.rpc"
             and e.get("ok") is True and "elapsed_ms" in e],
            "Google STT RPC duration from successful trace spans."),
        "submit_to_first_chunk_ms": latency(
            [(ref, elapsed) for ref, turn in turns if (elapsed := turn_timing(turn)) is not None],
            "Backend turn submission to first wire audio chunk. Replay playback acknowledgement is simulated."),
    }
    for key, rows in (("scenario_pass_rate", scored), ("booking_task_success_rate", booking),
                      ("provider_failure_rate", cases)):
        metrics[key]["sample_size"] = len(rows)
        metrics[key]["evidence_refs"] = [{"attempt_id": row["run_id"]} for row in rows]
    for key, errors, length in (("wer", "word_errors", "reference_words"),
                                ("cer", "character_errors", "reference_characters")):
        observations = [(ref, turn["observed"]) for ref, turn in turns
                        if mode == "audio" and turn.get("observed", {}).get(length, 0)]
        metrics[key] = rate(sum(obs[errors] for _, obs in observations), sum(obs[length] for _, obs in observations),
                            "Micro Levenshtein; NFC, Unicode casefold, regex word tokens; CER joins tokens with spaces.",
                            "exact_reference_counts_unavailable" if mode == "audio" else "transcript_replay")
        metrics[key]["sample_size"] = len(observations)
        metrics[key]["evidence_refs"] = [ref for ref, _ in observations]
    for key, unit, reason in (
        ("intent_accuracy", "ratio", "labelled_intents_required"),
        ("slot_accuracy", "ratio", "labelled_turn_slots_required"),
        ("address_accuracy", "ratio", "labelled_resolution_outcomes_required"),
        ("turn_detection", "count", "labelled_audio_boundaries_required"),
        ("stt_latency_ms", "ms", "speech_end_to_final_transcript_not_observed"),
        ("final_slot_accuracy", "ratio", "field_level_oracles_required"),
        ("tool_call_accuracy", "ratio", "tool_argument_oracles_required"),
        ("response_latency_ms", "ms", "speech_end_to_useful_device_audio_not_observed"),
        ("booking_completion_time_ms", "ms", "request_start_to_customer_outcome_not_observed"),
        ("transaction_error_rate", "ratio", "transaction_oracles_required"),
    ):
        metrics[key] = {"status": "not_measured", "value": None, "unit": unit, "reason": reason,
                        "sample_size": 0, "method": None, "evidence_refs": []}
    return {"sample": sample, "metrics": metrics}


def build_report(batch, rows, traces, *, expected=(), unreadable=0, source="sanitized_replay_export",
                 trace_file=None, include_transcripts=False):
    if not isinstance(batch, str) or not CASE_ID.fullmatch(batch):
        raise ValueError("Invalid batch ID.")
    expected = set(expected)
    cases = {}
    cohorts = {}
    attempts_by_cohort = defaultdict(list)
    repeats = Counter()
    manifest_bytes = replay.MANIFEST.read_bytes()
    manifest_hash = sha256(manifest_bytes).hexdigest()
    references = {(case["id"], turn["id"]): turn["reference"]
                  for case in json.loads(manifest_bytes)["cases"] for turn in case["turns"]}
    for index, (row, trace) in enumerate(zip(rows, traces, strict=True)):
        if any(row.get(field) != trace.get(field) for field in MATCH_FIELDS):
            raise ValueError("Summary and trace identify different replay attempts.")
        case_id, mode = row["case"], row["mode"]
        if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id) or mode not in replay.PLAYBACK:
            raise ValueError("Invalid case ID or mode in replay evidence.")
        group = {field: row.get(field) for field in GROUP_FIELDS}
        group["provider_profile"] = row.get("provider_profile")
        group_id = sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()[:16]
        repeats[group_id, case_id] += 1
        attempt = repeats[group_id, case_id]
        run_id = f"a{index + 1}"
        case = {field: row.get(field) for field in ROW_FIELDS if field not in GROUP_FIELDS}
        case.update({field: trace[field] for field in TRACE_FIELDS if field in trace})
        case.update(run_id=run_id, group_id=group_id, mode=mode, attempt=attempt)
        case["audio_input_sha256"] = audio_input_fingerprint(case.get("turns", [])) if mode == "audio" else None
        case["in_plan"] = (case_id, mode) in expected if expected else None
        cohorts[group_id] = {"id": group_id, "mode": mode, "runtime_sha256": group["runtime_sha256"],
                             "dataset": {"manifest_sha256": group["manifest_sha256"],
                                         "schema_sha256": group["manifest_schema_sha256"]},
                             "providers": group["provider_profile"]}
        attempts_by_cohort[group_id].append(case)
        scenario = cases.setdefault((case_id, mode), {"case_id": case_id, "mode": mode,
                                                      "in_plan": case["in_plan"], "attempts": []})
        entry = {
            "id": run_id, "cohort_id": group_id, "number": attempt,
            "execution": {"started_at": case["started_at"], "started_at_source": case["started_at_source"],
                          "status": case["execution_status"], "baseline_validity": case["baseline_validity"],
                          "verdict": case["product_result"], "failure_kind": case["failure_kind"]},
            "evidence": {"final_db_booking_count": case["final_db_booking_count"],
                         "audio_input_sha256": case["audio_input_sha256"], "booking_proof": case.get("booking_proof")},
            "turns": [turn_summary(turn, references.get((case_id, turn["id"]))
                                   if group["manifest_sha256"] == manifest_hash else None, include_transcripts,
                                   turn_timing(turn))
                      for turn in case.get("turns", [])],
        }
        if include_transcripts:
            entry["trace_file"] = row["trace_file"]
        if source == "sanitized_replay_export":
            entry["trace_index"] = index
        scenario["attempts"].append(entry)
    coverage = {}
    metrics = defaultdict(dict)
    for cohort_id, attempts in attempts_by_cohort.items():
        summary = summarize_group(attempts, expected, cohorts[cohort_id]["mode"])
        coverage[cohort_id] = summary["sample"]
        for metric_id, measurement in summary["metrics"].items():
            metrics[metric_id][cohort_id] = measurement
    measured, unavailable = summarize_metrics(metrics, cohorts)
    return {
        "schema_version": "3.0", "artifact_type": "gsm08_voice_evaluation",
        "purpose": "Đánh giá các kịch bản hội thoại và giao dịch đặt xe.",
        "run": {"batch_id": batch, "source": source, "metric_reference": PRD, "cohorts": list(cohorts.values()),
                "trace_file": trace_file, "visibility": "private_qa" if include_transcripts else "shareable",
                "transcripts": "reference_observed_and_agent_when_recorded" if include_transcripts
                else "reference_from_matching_manifest_only"},
        "sample": {"attempts": sum(len(rows) for rows in attempts_by_cohort.values()), "unique_case_modes": len(cases),
                   "planned": len(expected) if expected else None,
                   "planned_cases": [f"{case}:{mode}" for case, mode in sorted(expected)] if expected else None,
                   "missing_cases": [f"{case}:{mode}" for case, mode in sorted(expected - cases.keys())],
                   "unreadable_artifacts": unreadable, "by_cohort": coverage},
        "metrics": measured,
        "not_measured": unavailable,
        "cases": list(cases.values()),
        "limitations": [
            "Điểm ca và độ trễ lấy lần thử cuối trong cùng nhóm. Tỷ lệ lỗi provider tính trên tất cả lần thử trong suite.",
            "Ca có WAV khác nhau giữa các lần thử trong cùng nhóm được loại khỏi phép đo chất lượng và độ trễ.",
            "Chỉ hiển thị lời chuẩn từ manifest khi hash khớp. Lời thực nhận và lời agent thuộc artifact QA riêng.",
            "Trace giữ ở nguồn. Mốc WebSocket và ACK mô phỏng chưa đo thời gian đến lúc khách nghe được phản hồi.",
        ],
    }


def load_json(path):
    with path.open(encoding="utf-8-sig") as stream:
        artifact = json.load(stream)
    if not isinstance(artifact, dict):
        raise ValueError("Expected a JSON object.")
    return artifact


def planned_case(value):
    case, _, mode = value.partition(":")
    if not CASE_ID.fullmatch(case) or mode not in replay.PLAYBACK:
        raise argparse.ArgumentTypeError("Expected CASE:MODE (transcript or audio).")
    return case, mode


def collect_report(args):
    if args.batch:
        batch = replay.private_batch(args.batch)
        rows, traces, unreadable = read_batch(batch, args.include_transcripts)
        return build_report(batch.name, rows, traces, expected=args.expect, unreadable=unreadable,
                            source="private_replay_batch_filtered", include_transcripts=args.include_transcripts)
    summary = load_json(args.summary)
    trace_path = args.trace or args.summary.with_suffix(".trace.json")
    trace = load_json(trace_path)
    if (summary.get("artifact_type") != "summary" or trace.get("artifact_type") != "per_turn_trace"
            or summary.get("batch") != trace.get("batch")):
        raise ValueError("Use a matching pair of sanitized replay summary and trace exports.")
    path = trace_path.resolve()
    trace_file = path.relative_to(replay.ROOT).as_posix() if path.is_relative_to(replay.SHAREABLE_EXPORT_ROOT) else None
    return build_report(summary["batch"], summary["runs"], trace["runs"], expected=args.expect,
                        unreadable=summary.get("unreadable_artifacts", 0), trace_file=trace_file)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--batch", help="Read an existing private replay batch.")
    inputs.add_argument("--summary", type=Path, help="Read a previously sanitized replay export and its trace.")
    parser.add_argument("--trace", type=Path, help="Trace for --summary. Defaults to the matching .trace.json.")
    parser.add_argument("--expect", action="append", default=[], type=planned_case, metavar="CASE:MODE")
    parser.add_argument("--output", type=Path, required=True, help="Write to a new JSON file.")
    parser.add_argument("--include-transcripts", action="store_true",
                        help="Include raw QA transcript and reply in a report saved directly in the private batch.")
    parser.add_argument("--replay", nargs=argparse.REMAINDER, metavar="RUNNER_ARG",
                        help="Run one live replay in --batch, then write the evaluation. Put this option last.")
    args = parser.parse_args(argv)
    if args.trace and not args.summary:
        parser.error("--trace requires --summary.")
    if args.include_transcripts and not args.batch:
        parser.error("--include-transcripts requires a private --batch.")
    reserved = ("--summarize", "--preflight", "--export-results", "--export-name", "--batch")
    if args.replay is not None:
        flags = {arg.partition("=")[0] for arg in args.replay if arg.startswith("--")}
        if not args.batch or "--allow-live" not in flags or "--" in flags or any(
            name.startswith(flag) for flag in flags for name in reserved
        ):
            parser.error("--replay requires --batch and --allow-live. Place --replay last, with live runner arguments.")
    runner_exit = 0
    created = False
    try:
        if args.include_transcripts:
            args.output = replay.private_output(args.batch, args.output)
        validator = Draft202012Validator(load_json(SCHEMA_PATH), format_checker=FormatChecker())
        with args.output.open("x", encoding="utf-8") as stream:
            created = True
            if args.replay is not None:
                with redirect_stdout(sys.stderr):
                    runner_exit = replay.main([*args.replay, "--batch", args.batch])
            report = collect_report(args)
            validator.validate(report)
            stream.write(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        created = False
    except ValidationError as error:
        parser.error(f"Report does not match the evaluation schema at {error.json_path} ({error.validator}).")
    except (OSError, ValueError, KeyError, TypeError, replay.ReplayError) as error:
        parser.error(str(error))
    finally:
        if created:
            args.output.unlink(missing_ok=True)
    print(args.output)
    return runner_exit


if __name__ == "__main__":
    raise SystemExit(main())
