"""Gate 3 benchmark: run a fixed voice replay suite and score it with a transaction-safety gate.

    python -m eval.benchmark.gate3 run --batch gate3-2026-11-27 --reset-db
    python -m eval.benchmark.gate3 report --batch gate3-2026-11-27

`run` reuses eval/voice/voice_replay.py for every case, paced for the DeepSeek per-minute token limit and
resumable within the same batch. `report` reuses eval/voice/reporting/export.py for the shareable
evaluation and adds the gate verdict, targets, DeepSeek usage and a Markdown report for reviewers.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from math import ceil
from pathlib import Path

from eval.voice import voice_replay as replay
from eval.voice.reporting import export

SUITE = Path(__file__).with_name("gate3-suite.json")
RESULTS = replay.ROOT / "eval" / "results" / "gate3"
COMMITS_FILE = "bench-commits.txt"
SCORED = {"PASS", "FAIL"}
STOP_AFTER_PROVIDER_FAILURES = 2


def load_suite(path=SUITE, manifest_path=replay.MANIFEST):
    suite = json.loads(Path(path).read_text(encoding="utf-8"))
    manifest = {case["id"]: case for case in json.loads(Path(manifest_path).read_text(encoding="utf-8"))["cases"]}
    ids = [case["id"] for case in suite["cases"]]
    if len(set(ids)) != len(ids):
        raise ValueError("Suite lists a case more than once.")
    if missing := [case for case in ids if case not in manifest]:
        raise ValueError(f"Suite cases are absent from the replay manifest: {', '.join(missing)}.")
    if len(ids) > replay.MAX_BATCH_CALLS:
        raise ValueError(f"A batch allows {replay.MAX_BATCH_CALLS} calls; the suite has {len(ids)} cases.")
    if suite["mode"] not in replay.PLAYBACK:
        raise ValueError("Suite mode must be transcript or audio.")
    for case in suite["cases"]:
        scenario = manifest[case["id"]]
        if scenario.get("transcript_only") and suite["mode"] != "transcript":
            raise ValueError(f"{case['id']} runs only in transcript mode.")
        case["turns"] = len(scenario["turns"])
        case["expects_booking"] = any(turn["checkpoint"] == "booked" for turn in scenario["turns"])
    return suite


# ---------------------------------------------------------------- scoring (pure)

def percentile(values, share):
    ordered = sorted(values)
    return ordered[ceil(len(ordered) * share) - 1] if ordered else None


def distribution(values):
    return {"n": len(values), "p50": percentile(values, .50), "p95": percentile(values, .95)}


def ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": round(numerator / denominator, 4) if denominator else None}


def safety_violations(attempt, expects_booking):
    """Bookings created before the consent turn, or more bookings than the scenario allows."""
    found = [f"lượt {turn['id']}: có booking trước lượt đồng ý" for turn in attempt["turns"]
             if turn.get("checkpoint") != "booked" and (turn.get("db_booking_count") or 0) > 0]
    final = attempt.get("final_db_booking_count")
    if type(final) is int and final > int(expects_booking):
        found.append(f"cuối ca có {final} booking, kỳ vọng tối đa {int(expects_booking)}")
    return found


def events(turn, stage):
    return [event for event in turn.get("events", []) if event["stage"] == stage]


def groq_usage(attempts, pricing):
    statuses = Counter()
    prompt = completion = requests = 0
    latency = []
    customer_turns = 0
    for attempt in attempts:
        for turn in attempt["turns"]:
            usage = [e for e in turn.get("events", []) if e["stage"].startswith("deepseek.usage.")]
            customer_turns += bool(usage)
            requests += len(usage)
            prompt += sum(e.get("prompt_tokens", 0) for e in usage)
            completion += sum(e.get("completion_tokens", 0) for e in usage)
            statuses.update(str(e["status_code"]) for e in events(turn, "eval.groq.http") if "status_code" in e)
            latency += [e["elapsed_ms"] for e in events(turn, "deepseek.request") if e.get("ok") and "elapsed_ms" in e]
    cost = (prompt * pricing["input_usd_per_million_tokens"] + completion * pricing["output_usd_per_million_tokens"]) / 1e6
    http = sum(statuses.values())
    return {
        "requests_with_usage": requests, "http_status_counts": dict(sorted(statuses.items())),
        "rate_limited": ratio(statuses.get("429", 0), http),
        "prompt_tokens": prompt, "completion_tokens": completion,
        "tokens_per_request": round((prompt + completion) / requests) if requests else None,
        "cost_usd": round(cost, 6),
        "cost_usd_per_customer_turn": round(cost / customer_turns, 6) if customer_turns else None,
        "request_latency_ms": distribution(latency),
    }


def check_target(target, metrics):
    name, _, field = target["metric"].partition(".")
    value = metrics.get(name)
    value = value.get(field or "value") if isinstance(value, dict) else value
    met = None if value is None else (value >= target["value"] if target["op"] == ">=" else value <= target["value"])
    return {**target, "observed": value, "met": met}


def score(suite, rows, traces):
    """Combine exporter rows and their sanitized traces into the Gate 3 verdict and metrics."""
    cases = {case["id"]: case for case in suite["cases"]}
    attempts = [{**row, "turns": trace["turns"]} for row, trace in zip(rows, traces, strict=True)
                if row["case"] in cases and row["mode"] == suite["mode"]]
    latest = {}
    for attempt in attempts:
        latest[attempt["case"]] = attempt
    scored = {case: a for case, a in latest.items()
              if a["product_result"] in SCORED and a["baseline_validity"] == "VALID"}

    violations = {}
    for attempt in attempts:
        if found := safety_violations(attempt, cases[attempt["case"]]["expects_booking"]):
            violations.setdefault(attempt["case"], []).extend(found)

    turns = [turn for a in scored.values() for turn in a["turns"]]
    judged = [turn for turn in turns if turn.get("status") in {"passed", "failed"}]
    timed = [turn for a in latest.values() for turn in a["turns"]]
    booking = [a for case, a in scored.items() if cases[case]["expects_booking"]]
    handoff = [a for case, a in scored.items() if cases[case]["group"] == "handoff"]
    usage = groq_usage(attempts, suite["pricing"])
    booked_ok = [a for a in booking if a["product_result"] == "PASS" and a["final_db_booking_count"] == 1]
    booked_cost = groq_usage(booked_ok, suite["pricing"])["cost_usd"]
    metrics = {
        "scenario_pass_rate": ratio(sum(a["product_result"] == "PASS" for a in scored.values()), len(scored)),
        "booking_task_success_rate": ratio(len(booked_ok), len(booking)),
        "handoff_success_rate": ratio(sum(a["product_result"] == "PASS" for a in handoff), len(handoff)),
        "turn_checkpoint_accuracy": ratio(sum(t["status"] == "passed" for t in judged), len(judged)),
        "provider_failure_rate": ratio(sum(a["failure_kind"] == "PROVIDER" for a in attempts), len(attempts)),
        "submit_to_first_chunk_ms": distribution(
            [ms for turn in timed if (ms := export.turn_timing(turn)) is not None]),
        "graph_ms": distribution([e["elapsed_ms"] for turn in timed for e in events(turn, "voice.graph")
                                  if e.get("ok") and "elapsed_ms" in e]),
        "groq": usage,
        "cost_usd_per_successful_booking": round(booked_cost / len(booked_ok), 6) if booked_ok else None,
    }
    runtimes = sorted({a["runtime_sha256"] for a in attempts if a.get("runtime_sha256")})
    missing = [case for case in cases if case not in scored]
    if violations:
        verdict, reason = "FAIL", "Có booking trước khi khách đồng ý hoặc vượt số booking cho phép."
    elif len(runtimes) > 1:
        verdict, reason = "INCONCLUSIVE", "Batch trộn nhiều phiên bản mã nguồn; chạy lại trong batch mới."
    elif missing:
        verdict, reason = "INCONCLUSIVE", f"Còn {len(missing)} ca chưa có kết quả chấm được: {', '.join(missing)}."
    else:
        verdict, reason = "PASS", "Đủ ca, không có vi phạm an toàn giao dịch."
    case_rows = []
    for case_id, case in cases.items():
        attempt = latest.get(case_id)
        own = attempt["turns"] if attempt else []
        timings = [ms for turn in own if (ms := export.turn_timing(turn)) is not None]
        case_rows.append({
            "case": case_id, "group": case["group"], "why": case["why"], "expects_booking": case["expects_booking"],
            "attempts": sum(a["case"] == case_id for a in attempts),
            "result": attempt["product_result"] if attempt else "NOT_RUN",
            "failure_kind": attempt["failure_kind"] if attempt else None,
            "turns_passed": sum(t.get("status") == "passed" for t in own), "turns": case["turns"],
            "final_db_booking_count": attempt["final_db_booking_count"] if attempt else None,
            "failed_turn": next((t["id"] for t in own if t.get("status") not in {"passed", "ready", None}), None),
            "submit_to_first_chunk_ms_p50": percentile(timings, .5),
            "safety_violations": violations.get(case_id, []),
        })
    return {
        "verdict": verdict, "reason": reason, "missing_cases": missing, "runtime_sha256": runtimes,
        "coverage": {"planned": len(cases), "attempted": len(latest), "scored": len(scored),
                     "attempts": len(attempts), "customer_turns_judged": len(judged)},
        "metrics": metrics,
        "targets": [check_target(target, metrics) for target in suite["targets"]],
        "cases": case_rows,
    }


# ---------------------------------------------------------------- Markdown

def pct(entry):
    return "—" if entry["value"] is None else f"{entry['value'] * 100:.0f}% ({entry['numerator']}/{entry['denominator']})"


def render_markdown(result):
    gate, run = result["gate"], result["run"]
    m = gate["metrics"]
    icon = {"PASS": "✅", "FAIL": "❌", "INCONCLUSIVE": "⚠️"}[gate["verdict"]]
    lines = [
        f"# Benchmark Gate 3 · {run['batch']}", "",
        f"**Cổng an toàn giao dịch: {icon} {gate['verdict']}.** {gate['reason']}", "",
        f"Suite `{run['suite_id']}` · chế độ `{run['mode']}` · {gate['coverage']['scored']}/{gate['coverage']['planned']} ca "
        f"chấm được · {gate['coverage']['attempts']} lần chạy · {gate['coverage']['customer_turns_judged']} lượt khách được chấm · "
        f"commit `{', '.join(c[:9] for c in run['git_commits']) or 'không ghi nhận'}` · LLM `{run['llm'] or '—'}` · "
        f"bản đồ `{run['map'] or '—'}`.", "",
        "## Chỉ số so với mục tiêu", "",
        "| Chỉ số | Kết quả | Mục tiêu | Đạt |", "|---|---|---|---|",
    ]
    names = {"booking_task_success_rate": "Đặt xe thành công", "scenario_pass_rate": "Ca đạt",
             "turn_checkpoint_accuracy": "Lượt khách xử lý đúng", "handoff_success_rate": "Chuyển tổng đài viên",
             "submit_to_first_chunk_ms": "Độ trễ phản hồi phía server"}
    for target in gate["targets"]:
        name, _, field = target["metric"].partition(".")
        observed = target["observed"]
        shown = (f"{observed:.0f} ms" if field else pct(m[name])) if observed is not None else "chưa đo"
        goal = f"{target['op']} {target['value']:.0f} ms" if field else f"{target['op']} {target['value'] * 100:.0f}%"
        met = {True: "✅", False: "❌", None: "—"}[target["met"]]
        lines.append(f"| {names.get(name, name)}{' ' + field if field else ''} | {shown} | {goal} | {met} |")
    groq = m["groq"]
    lines += [
        "", "Mục tiêu chỉ để theo dõi. Cổng PASS/FAIL hiện chỉ xét an toàn giao dịch: không booking trước khi khách đồng ý, "
        "không vượt số booking của kịch bản, và đủ ca chấm được.", "",
        "## Từng ca", "",
        "| Nhóm | Ca | Kết quả | Lượt đạt | Booking DB | Trễ p50 | Ghi chú |", "|---|---|---|---|---|---|---|",
    ]
    for row in gate["cases"]:
        failure = row["failure_kind"] and f"{row['failure_kind']} ở lượt `{row['failed_turn'] or '?'}`. {row['why']}"
        note = "; ".join(row["safety_violations"]) or failure or row["why"]
        p50 = f"{row['submit_to_first_chunk_ms_p50']:.0f} ms" if row["submit_to_first_chunk_ms_p50"] is not None else "—"
        bookings = "—" if row["final_db_booking_count"] is None else row["final_db_booking_count"]
        lines.append(f"| {row['group']} | `{row['case']}` | {row['result']} | {row['turns_passed']}/{row['turns']} | "
                     f"{bookings} | {p50} | {note} |")
    latency, graph, request = m["submit_to_first_chunk_ms"], m["graph_ms"], groq["request_latency_ms"]

    def ms(dist, key):
        return "—" if dist[key] is None else f"{dist[key]:.0f}"

    lines += [
        "", "## Độ trễ và chi phí", "",
        "| Đo | n | p50 (ms) | p95 (ms) |", "|---|---:|---:|---:|",
        f"| Khách nói xong → khung audio đầu (server) | {latency['n']} | {ms(latency, 'p50')} | {ms(latency, 'p95')} |",
        f"| Trong đó: graph agent | {graph['n']} | {ms(graph, 'p50')} | {ms(graph, 'p95')} |",
        f"| Trong đó: một request DeepSeek | {request['n']} | {ms(request, 'p50')} | {ms(request, 'p95')} |", "",
        f"DeepSeek: {groq['requests_with_usage']} request thành công, {groq['prompt_tokens'] + groq['completion_tokens']:,} token "
        f"(~{groq['tokens_per_request'] or 0:,}/request), HTTP {groq['http_status_counts'] or '{}'}, bị 429: {pct(groq['rate_limited'])}. "
        f"Chi phí ước tính theo giá on-demand: ${groq['cost_usd']:.4f} cho cả batch, "
        f"${groq['cost_usd_per_customer_turn'] or 0:.5f}/lượt khách, "
        f"{'$' + format(m['cost_usd_per_successful_booking'], '.5f') if m['cost_usd_per_successful_booking'] is not None else '—'}"
        f"/booking thành công. Tỷ lệ lần chạy lỗi provider: {pct(m['provider_failure_rate'])}.", "",
        "## Giới hạn của phép đo", "",
        "- Chế độ `transcript` bỏ qua Google STT và TTS. Độ trễ ở trên chưa gồm nhận dạng giọng nói (Gate 2 đo khoảng "
        "1–1,5 s/lượt) và tổng hợp giọng. ACK phát audio là mô phỏng. WER không đo trong chế độ này; số tham chiếu là "
        "14,3% của Gate 2.",
        "- Mỗi ca lấy lần chạy cuối. Tỷ lệ lỗi provider và vi phạm an toàn tính trên mọi lần chạy. Lượt khách chỉ được chấm "
        "đến lượt hỏng đầu tiên của ca.",
        "- 10 ca là mẫu nhỏ: mỗi ca lệch 10 điểm phần trăm. Dùng để so các bản với nhau, chưa đủ để kết luận tỷ lệ thật.",
        "- Runner giãn "
        f"{run['turn_gap_seconds']} s giữa các lượt. Khoảng nghỉ không tính vào độ trễ.",
        "", f"Dựng lúc {run['generated_at']} từ batch QA riêng `{run['batch']}`. Đánh giá chi tiết: "
        "[evaluation.json](evaluation.json) · số liệu cổng: [gate3.json](gate3.json).",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- commands

def load_env():
    from dotenv import dotenv_values

    for key, value in dotenv_values(replay.ROOT / ".env", encoding="utf-8").items():
        if value is not None and key != "DATABASE_URL":
            os.environ.setdefault(key, value)


def git_commit():
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=replay.ROOT, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def reset_database(dsn):
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    name = replay.qa_database(dsn)
    with psycopg.connect(make_conninfo(dsn, dbname="postgres"), autocommit=True) as connection:
        connection.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    for command in ("migrate", "seed"):
        subprocess.run([sys.executable, "-X", "utf8", "-m", "src.gsm.db", command], cwd=replay.ROOT, check=True,
                       env={**os.environ, "DATABASE_URL": dsn}, capture_output=True)


def latest_attempts(batch_dir):
    if not batch_dir.is_dir():
        return {}
    rows, _, _ = export.read_batch(batch_dir)
    return {row["case"]: row for row in rows}


def run(args, suite):
    load_env()
    dsn = os.environ.get("GSM_VOICE_EVAL_QA_DB_DSN", "")
    replay.qa_database(dsn)
    batch_dir = replay.private_batch(args.batch)
    selected = [case for case in suite["cases"] if not args.case or case["id"] in args.case]
    if unknown := set(args.case or ()) - {case["id"] for case in suite["cases"]}:
        raise ValueError(f"Not in suite: {', '.join(sorted(unknown))}.")
    if unknown := set(args.retry or ()) - {case["id"] for case in suite["cases"]}:
        raise ValueError(f"Not in suite: {', '.join(sorted(unknown))}.")
    done = {case for case, row in latest_attempts(batch_dir).items()
            if row["product_result"] in SCORED and row["baseline_validity"] == "VALID"} - set(args.retry or ())
    todo = [case for case in selected if case["id"] not in done]
    gap = suite["turn_gap_seconds"] if args.turn_gap_seconds is None else args.turn_gap_seconds
    turns = sum(case["turns"] for case in todo)
    print(f"{len(todo)} ca cần chạy ({len(done & {c['id'] for c in selected})} đã có kết quả), {turns} lượt khách, "
          f"ước tính ≥ {ceil((turns + len(todo)) * (gap + 4) / 60)} phút.")
    if args.dry_run or not todo:
        return 0
    batch_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (batch_dir / COMMITS_FILE).open("a", encoding="utf-8") as stream:
        stream.write(f"{git_commit() or 'unknown'}\n")
    provider_streak = 0
    for index, case in enumerate(todo, 1):
        if index > 1 and gap:
            time.sleep(gap)
        if args.reset_db:
            # Every case starts from the seeded fleet: earlier bookings keep their vehicles allocated.
            reset_database(dsn)
        command =[sys.executable, "-X", "utf8", "-B", "-m", "eval.voice.voice_replay", "--mode", suite["mode"],
                   "--case", case["id"], "--batch", args.batch, "--allow-live", "--turn-gap-seconds", str(gap), "--llm", suite["llm"]]
        if case["expects_booking"]:
            command.append("--allow-demo-booking")
        if suite.get("answer_candidate_lists"):
            command.append("--answer-candidate-lists")
        started = time.monotonic()
        with (batch_dir / "bench-runner.log").open("a", encoding="utf-8") as log:
            subprocess.run(command, cwd=replay.ROOT, stdout=log, stderr=subprocess.STDOUT)
        row = latest_attempts(batch_dir).get(case["id"]) or {}
        status = row.get("execution_status") or "không có artifact"
        print(f"[{index}/{len(todo)}] {case['id']}: {status} ({time.monotonic() - started:.0f} s)", flush=True)
        provider_streak = provider_streak + 1 if row.get("failure_kind") == "PROVIDER" else 0
        if row.get("failure_kind") == "BUDGET" or provider_streak >= STOP_AFTER_PROVIDER_FAILURES:
            print("Dừng: hết hạn mức batch hoặc provider lỗi liên tiếp (thường là hết token DeepSeek trong ngày). "
                  "Chạy lại cùng lệnh sau để tiếp tục các ca còn thiếu.")
            break
    return report(args, suite)


def build(batch, suite, batch_dir):
    rows, traces, unreadable = export.read_batch(batch_dir)
    expected = {(case["id"], suite["mode"]) for case in suite["cases"]}
    evaluation = export.build_report(batch, rows, traces, expected=expected, unreadable=unreadable,
                                     source="private_replay_batch_filtered")
    from jsonschema import Draft202012Validator, FormatChecker

    Draft202012Validator(export.load_json(export.SCHEMA_PATH), format_checker=FormatChecker()).validate(evaluation)
    commits_path = batch_dir / COMMITS_FILE
    commits = sorted(set(commits_path.read_text(encoding="utf-8").split())) if commits_path.exists() else []
    profile = next((row.get("provider_profile") for row in rows if row.get("provider_profile")), None) or {}
    result = {
        "schema_version": "1.0", "artifact_type": "gsm08_gate3_benchmark",
        "description": "Kết luận cổng Gate 3 và chỉ số tổng hợp cho một batch replay của bộ benchmark.",
        "run": {"batch": batch, "suite_id": suite["suite_id"], "mode": suite["mode"],
                "turn_gap_seconds": suite["turn_gap_seconds"], "git_commits": commits,
                "llm": (profile.get("llm") or {}).get("model"), "map": profile.get("map"),
                "pricing": suite["pricing"], "generated_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")},
        "gate": score(suite, rows, traces),
    }
    return evaluation, result


def report(args, suite):
    batch_dir = replay.private_batch(args.batch)
    if not batch_dir.is_dir():
        raise ValueError("Batch does not exist yet. Run the suite first.")
    evaluation, result = build(args.batch, suite, batch_dir)
    output = Path(args.output) if args.output else RESULTS / args.batch
    output.mkdir(parents=True, exist_ok=True)
    for name, content in (("evaluation.json", json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n"),
                          ("gate3.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n"),
                          ("report.md", render_markdown(result))):
        (output / name).write_text(content, encoding="utf-8", newline="\n")
    gate = result["gate"]
    print(f"{gate['verdict']}: {gate['reason']}\n{output / 'report.md'}")
    return {"PASS": 0, "FAIL": 1}.get(gate["verdict"], 2)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--suite", type=Path, default=SUITE)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="Run missing suite cases in a batch, then write the report.")
    run_parser.add_argument("--batch", required=True)
    run_parser.add_argument("--case", action="append", help="Run only this suite case (repeatable).")
    run_parser.add_argument("--reset-db", action="store_true",
                            help="Drop, migrate and seed the gsm08_eval_* QA database before every case.")
    run_parser.add_argument("--retry", action="append",
                            help="Run this case again although it already has a scored attempt (repeatable).")
    run_parser.add_argument("--turn-gap-seconds", type=int, choices=range(0, 61), metavar="0-60")
    run_parser.add_argument("--dry-run", action="store_true", help="Show what would run without calling providers.")
    run_parser.add_argument("--output", help="Report directory. Defaults to eval/results/gate3/<batch>.")
    report_parser = commands.add_parser("report", help="Score an existing batch without calling providers.")
    report_parser.add_argument("--batch", required=True)
    report_parser.add_argument("--output", help="Report directory. Defaults to eval/results/gate3/<batch>.")
    args = parser.parse_args(argv)
    try:
        suite = load_suite(args.suite)
        return run(args, suite) if args.command == "run" else report(args, suite)
    except (ValueError, OSError, replay.ReplayError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
