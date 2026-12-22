"""Compare address judges on the same labelled, frozen candidates. No map or booking writes."""

import argparse
import hashlib
import json
import math
import statistics
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path

import requests

from src.agents import voice_address_judge as judge
from src.agents.voice_address_judge import jev_payload, jev_verdict
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.jev import JevClient
from src.services.voice_booking.support import ROOT

CASES = Path(__file__).with_name("cases.jsonl")


def examples(path):
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        case = json.loads(line)
        for field in ("id", "description", "origin", "utterance", "query"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                raise ValueError(f"Missing {field} on line {number}")
        role = case["role"]
        if role not in {"pickup", "dropoff"} or case["id"] in seen:
            raise ValueError("Invalid role or duplicate case ID")
        seen.add(case["id"])
        candidates = case["candidates"]
        if not isinstance(candidates, list) or not candidates or not all(
            isinstance(pair, list) and len(pair) == 2
            and all(isinstance(text, str) and text.strip() for text in pair)
            for pair in candidates
        ):
            raise ValueError(f"Invalid candidate list for {case['id']}")
        matches = case["matches"]
        if not isinstance(matches, list) or not all(type(i) is int and 1 <= i <= len(candidates) for i in matches):
            raise ValueError(f"Invalid candidate indices for {case['id']}")
        if matches != sorted(set(matches)) or (case["action"] == "ASK" and len(matches) == 1):
            raise ValueError(f"Invalid shortlist for {case['id']}")
        options = [{"id": f"{role}-{i}", "name": name, "label": label}
                   for i, (name, label) in enumerate(candidates, 1)]
        endpoints = {r: {"query": None, "candidates": []} for r in ("pickup", "dropoff")}
        endpoints[role] = {"query": case["query"], "candidates": options}
        state = {"service_region": "VIETNAM", "utterance": case["utterance"], "endpoints": endpoints}
        expected = {"action": case["action"], "ids": [f"{role}-{i}" for i in case["matches"]]}
        refs = {r: {c["id"]: None for c in value["candidates"]} for r, value in endpoints.items()}
        if judge._validated_verdict({**dict.fromkeys(endpoints, {"action": "KEEP", "ids": []}),
                                     role: expected}, refs) is None:
            raise ValueError(f"Invalid answer key for {case['id']}")
        yield case, state, expected


def summary(rows):
    completed = [r for r in rows if "error" not in r]
    model_responses = sum(r.get("failure_kind") != "provider_error" for r in rows)
    times = sorted(r["ms"] for r in completed)
    tokens = {k: sum(r.get("usage", {}).get(k, 0) for r in rows) for k in ("input_tokens", "output_tokens")}
    rates = (.042, 0) if rows[0]["provider"] == "jev" else (.30, 1.20)
    return {"attempted": len(rows), "completed": len(completed), "model_responses": model_responses,
            "invalid_outputs": model_responses - len(completed), "provider_errors": len(rows) - model_responses,
            "correct": sum(r["correct"] for r in rows),
            "wrong_propose": sum(r["actual"]["action"] == "PROPOSE" and not r["correct"] for r in completed),
            "p50_ms": statistics.median(times) if times else None,
            "p95_ms": times[math.ceil(.95 * len(times)) - 1] if times else None,
            **tokens, "usage_reported": sum(bool(r.get("usage")) for r in rows),
            "estimated_usd_at_list_or_peak_uncached_rates": round(
                (tokens["input_tokens"] * rates[0] + tokens["output_tokens"] * rates[1]) / 1_000_000, 8)}


def run(cases, names, output):
    rows = []
    ledger = ROOT / ".venv/address-ab/usage.jsonl"
    with ExitStack() as stack:
        session = stack.enter_context(requests.Session())
        deepseek = DeepSeekBookingClient(session=session, ledger=ledger) if "deepseek" in names else None
        jev = JevClient(ledger=ledger) if "jev" in names else None
        if jev is not None:
            stack.callback(jev.close)
        metadata = {}

        def record(response, **_kwargs):
            metadata["http_status"] = response.status_code
            if response.ok:
                body = response.json()
                usage = body.get("usage", {})
                metadata.update(model=body.get("model"), usage={k: usage[k] for k in ("input_tokens", "output_tokens")
                                                                if type(usage.get(k)) is int})

        session.hooks["response"].append(record)
        for index, (case, state, expected) in enumerate(cases):
            for name in (names if index % 2 == 0 else names[::-1]):
                metadata.clear()
                row = {"case_id": case["id"], "description": case["description"], "provider": name,
                       "origin": case["origin"], "expected": expected}
                start = time.perf_counter()
                try:
                    if name == "deepseek":
                        verdict = judge._judge(deepseek, state)
                    else:
                        payload = jev_payload(state)
                        response = jev.post(payload)
                        record(response)
                        verdict = jev_verdict(state, payload, response.json())
                    row["actual"] = verdict[case["role"]]
                except (ValueError, KeyError, TypeError, OSError, requests.RequestException) as error:
                    if isinstance(error, requests.HTTPError) and error.response is not None:
                        metadata["http_status"] = error.response.status_code
                    row["error"] = type(error).__name__
                    row["failure_kind"] = ("invalid_output" if 200 <= metadata.get("http_status", 0) < 300
                                           else "provider_error")
                row.update(metadata)
                row["ms"] = round(1000 * (time.perf_counter() - start))
                row["correct"] = row.get("actual") == expected
                rows.append(row)
    result = {"measured_utc": datetime.now(UTC).isoformat(), "cases_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
              "rules_sha256": hashlib.sha256(judge._PROMPT.encode("utf-8")).hexdigest(),
              "scope": "live address judge only; frozen candidate lists; scored before Place verification",
              "providers": {name: summary([r for r in rows if r["provider"] == name]) for name in names}, "rows": rows}
    if len(names) == 2:
        result["paired"] = paired(rows)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def paired(rows):
    decisions = {}
    for row in rows:
        decisions.setdefault(row["case_id"], {})[row["provider"]] = row
    pairs = [(items["deepseek"], items["jev"]) for items in decisions.values() if all(
        name in items and ("actual" in items[name] or items[name].get("failure_kind") == "invalid_output")
        for name in ("deepseek", "jev"))]
    return {"responses_from_both": len(pairs),
            "completed_by_both": sum("actual" in a and "actual" in b for a, b in pairs),
            "incomplete_pairs": len(decisions) - len(pairs),
            "both_correct": sum(a["correct"] and b["correct"] for a, b in pairs),
            "both_wrong": sum(not a["correct"] and not b["correct"] for a, b in pairs),
            "only_deepseek_correct": sum(a["correct"] and not b["correct"] for a, b in pairs),
            "only_jev_correct": sum(b["correct"] and not a["correct"] for a, b in pairs),
            "disagree": [a["case_id"] for a, b in pairs if a.get("actual") != b.get("actual")]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--provider", choices=("deepseek", "jev", "both"), required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--limit", type=int, help="Run only the first N fixtures")
    args = cli.parse_args()
    if args.limit is not None and args.limit < 1:
        cli.error("--limit must be positive")
    cases = list(examples(CASES))[:args.limit]
    names = ["deepseek", "jev"] if args.provider == "both" else [args.provider]
    try:
        result = run(cases, names, args.output)
    except ValueError as error:
        cli.error(str(error))
    print(json.dumps(result["providers"], indent=2))
    return int(any(p["completed"] < p["attempted"] for p in result["providers"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
