"""Score transcript-only synthetic dialogues locally, with a separate opt-in NLU probe."""
import argparse
import asyncio
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import private_path
from .journey_path import next_index
from .transcript_cases import DATA
from .transcript_driver import execute_case
from .transcript_fares import VERSION as FARE_BINDING
from .transcript_fares import fare_binding
from .transcript_speech import audible_amount, fold, spoken_question, words_match

DUPLICATE_REPLY = "immediate_verbatim_double_v1"


def immediate_verbatim_double(text):
    """Flag a whole reply of the form X + whitespace + X within one turn."""
    if not text or not text.strip():
        return None
    return re.fullmatch(r"(.+?)\s+\1", text.strip(), flags=re.DOTALL) is not None


def expected_path(case):
    turns = case["turns"]
    by_id = {t["id"]: i for i, t in enumerate(turns)}
    index = 0
    path = []
    for _ in range(case.get("max_turns", len(turns))):
        label = turns[index]
        path.append(label)
        index = next_index(turns, index, {"reply_kind": label["expected"].get("reply")}, by_id)
        if index is None:
            return path
    raise ValueError("Authored gold path exceeds turn limit")


def score(case, rows, *, fixture=True):
    """Compare the full ordered path, including missing and unexpected turns."""
    details = []
    labels = expected_path(case)
    for i in range(max(len(rows), len(labels))):
        label = labels[i] if i < len(labels) else {}
        actual = rows[i] if i < len(rows) else {}
        expected, observed = label.get("expected", {}), actual.get("observed", {})
        checks = {"turn_id": bool(label and actual) and actual["turn_id"] == label["id"]}
        for field, value in expected.items():
            if field == "words":
                if not value:
                    continue
                checks[field] = bool(actual) and words_match(value, actual.get("text", ""), expected.get("reply"))
            elif field == "amounts_vnd":
                checks[field] = all(
                    audible_amount(actual.get("text", ""), amount, allow_shorthand=expected.get("reply") == "prices")
                    for amount in value
                )
            elif field == "spoken_question":
                checks[field] = spoken_question(value, actual.get("text", ""))
            elif field == "natural_wording":
                checks[field] = bool(actual) and "ghim" not in fold(actual.get("text", "")).split()
            else:
                checks[field] = field in observed and observed[field] == value
        binding = fare_binding(case.get("case_id"), label.get("id"), expected.get("reply") if fixture else None, actual)
        details.append({FARE_BINDING: binding, "turn_id": label.get("id"), "description": label.get("description"),
                        "expected": expected, "actual": observed, "reply_text": actual.get("text"),
                        "diagnostics": {DUPLICATE_REPLY: immediate_verbatim_double(actual.get("text"))},
                        "scored": list(checks), "failed": [key for key, passed in checks.items() if not passed]})
    return details


@contextmanager
def provider(model, limit):
    usage = Counter()
    if model == "fixture":
        yield None, usage
        return
    from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
    from src.services.voice_booking.deepseek import DeepSeekBookingClient

    with TemporaryDirectory() as private:
        client = DeepSeekBookingClient(ledger=Path(private) / "usage.jsonl")
        complete = client.complete
        def bounded(payload):
            if usage["calls"] >= limit:
                usage["blocked"] += 1
                raise ValueError("Live sample limit exhausted")
            usage["calls"] += 1
            try:
                result = complete(payload)
                if result.status_code != 200:
                    usage["http_errors"] += 1
                for key, amount in result.json().get("usage", {}).items():
                    if type(amount) is int:
                        usage[key] += amount
                return result
            except Exception:
                usage["request_errors"] += 1
                raise
        client.complete = bounded
        try:
            yield GsmVoiceUnderstanding(client), usage
        finally:
            client.close()


async def run(cases, model, limit, details=None):
    families = defaultdict(Counter)
    duplicates = {"evaluated": 0, "flagged": 0}
    bindings = dict.fromkeys(("applicable", "not_applicable", "pass", "contradiction", "inconclusive",
                              "legacy_passed_applicable", "legacy_and_binding_passed"), 0)
    checks_failed, checks_scored, failed_ids, errors = Counter(), Counter(), [], {}
    with provider(model, limit) as (nlu, usage):
        for case in cases:
            group = families[case["family"]]
            group.setdefault("passed_cases", 0)
            group["cases"] += 1
            rows = []
            try:
                await execute_case(case, nlu, observed=rows)
            except Exception as exc:
                errors[case["case_id"]] = type(exc).__name__
            results = score(case, rows, fixture=model == "fixture")
            group["observed_turns"] += len(rows)
            group["turns"] += len(expected_path(case))
            group["passed_turns"] += sum(not row["failed"] for row in results)
            if any(row["failed"] for row in results) or case["case_id"] in errors:
                failed_ids.append(case["case_id"])
            else:
                group["passed_cases"] += 1
            for row in results:
                status = row[FARE_BINDING]["status"]
                bindings[status] += 1
                if status != "not_applicable":
                    bindings["applicable"] += 1
                    bindings["legacy_passed_applicable"] += int(not row["failed"])
                    bindings["legacy_and_binding_passed"] += int(status == "pass" and not row["failed"])
                checks_failed.update(row["failed"])
                checks_scored.update(row["scored"])
                duplicate = row["diagnostics"][DUPLICATE_REPLY]
                if duplicate is not None:
                    duplicates["evaluated"] += 1
                    duplicates["flagged"] += int(duplicate)
            if details:
                details.write(json.dumps({"case_id": case["case_id"], "description": case["description"],
                                          "family": case["family"], "turns": results}, ensure_ascii=False) + "\n")
    totals = sum(families.values(), Counter())
    return dict(mode=model+"-understanding/fixed-tools", totals=dict(totals), families=dict(families),
                field_definitions={"natural_wording": "Observed turn without the normalized whole token 'ghim'."},
                diagnostics={DUPLICATE_REPLY: duplicates},
                **{FARE_BINDING: bindings},
                field_denominators=checks_scored, failed_fields=checks_failed,
                failed_cases=failed_ids, errors=errors, provider=usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--case", action="append", dest="ids")
    parser.add_argument("--nlu", choices=["fixture", "deepseek"], default="fixture")
    parser.add_argument("--max-requests", type=int)
    parser.add_argument("--details", type=Path, help="New private per-turn JSONL output")
    args = parser.parse_args()
    if args.nlu == "deepseek" and (not args.ids or (args.max_requests or 0) < 1):
        parser.error("DeepSeek requires explicit --case IDs and a positive --max-requests")
    raw = args.data.read_bytes()
    cases = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    if args.ids:
        cases = [c for c in cases if c["case_id"] in args.ids]
        if {c["case_id"] for c in cases} != set(args.ids):
            parser.error("Unknown case ID")
    if not cases or len({c["case_id"] for c in cases}) != len(cases):
        parser.error("Empty dataset or duplicate case IDs")
    with private_path(args.details).open("x", encoding="utf-8") if args.details else nullcontext() as stream:
        result = asyncio.run(run(cases, args.nlu, args.max_requests, stream))
    result["dataset_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return int(bool(result["failed_cases"] or result[FARE_BINDING]["contradiction"] or
                    result[FARE_BINDING]["inconclusive"] or result["provider"].get("blocked") or
                    result["provider"].get("request_errors") or result["provider"].get("http_errors")))


if __name__ == "__main__":
    sys.exit(main())
