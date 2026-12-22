"""Summarize the paired browser render probe without launching a browser."""

import argparse
import json
import math
from itertools import product
from pathlib import Path

DELAYS = (0, 150, 450, 900)
DURATIONS = (1, 3, 8)
LEADS = (650, 350)


def stats(values):
    ordered = sorted(values)
    if not ordered:
        return {"n": 0}
    n = len(ordered)
    return {
        "n": n,
        "min": round(ordered[0], 3),
        "p50": round(ordered[math.ceil(n * 0.50) - 1], 3),
        "p95": round(ordered[math.ceil(n * 0.95) - 1], 3),
        "max": round(ordered[-1], 3),
    }


def validate(report):
    rows = report["rows"]
    repeats = report["repeats"]
    expected = set(product(range(repeats), DURATIONS, DELAYS))
    actual = {(r["rep"], r["duration"], r["delay"]) for r in rows}
    if not expected or actual != expected or len(rows) != len(expected):
        raise ValueError("Expected each repetition, duration and delay exactly once")
    if report["extra"]["rate"] != 16000:
        raise ValueError("This PCM protocol requires a 16 kHz context")
    for row in rows:
        if sorted(a["lead"] for a in row["result"]) != sorted(LEADS):
            raise ValueError("Expected one observation from each lead for every pair")
        for arm in row["result"]:
            if arm["firstSignalMs"] is None:
                raise ValueError("Missing onset in pair; investigate before publishing quantiles")
            for elapsed, observed in arm["gaps"]:
                if not (type(elapsed) is int and type(observed) is int and 0 <= observed <= elapsed):
                    raise ValueError("Invalid gap sample counts")


def summarize_arm(rows, lead):
    arms = [a for r in rows for a in r["result"] if a["lead"] == lead]
    observed_gaps = [[z / 16 for _, z in a["gaps"] if z] for a in arms]
    skips = [[(e - z) / 16 for e, z in a["gaps"] if e > z] for a in arms]
    return {
        "first_signal_ms": stats(a["firstSignalMs"] for a in arms),
        "gapped_responses": sum(bool(gaps) for gaps in observed_gaps),
        "clock_skip_responses": sum(bool(gaps) for gaps in skips),
        "max_clock_skip_ms": max((g for gaps in skips for g in gaps), default=0),
        "gap_over_100_ms_responses": sum(any(g > 100 for g in gaps) for gaps in observed_gaps),
        "all_internal_gap_ms": stats(g for gaps in observed_gaps for g in gaps),
        "ack_exactly_one": sum(a["ackCount"] == 1 for a in arms),
        "ack_output_after_last_sample_ms": stats(a["ackMinusLastMs"] for a in arms if a["ackMinusLastMs"] is not None),
        "sample_count_matches": sum(a["samples"] == r["duration"] * 16000 for r, a in zip(rows, arms)),
        "errors": sum(len(a["errors"]) for a in arms),
    }


def summarize(report):
    validate(report)
    rows = report["rows"]
    treatments = {}
    for delay in DELAYS:
        group = [r for r in rows if r["delay"] == delay]
        savings = []
        for row in group:
            onset = {a["lead"]: a["firstSignalMs"] for a in row["result"]}
            savings.append(onset[650] - onset[350])
        treatments[str(delay)] = {
            "paired_first_signal_saved_ms": stats(savings),
            **{str(lead): summarize_arm(group, lead) for lead in LEADS},
        }
    return {
        "pairs": len(rows),
        "total_stale_accepted": sum(r["staleAccepted"] for r in rows),
        "worst_case_schedule_lateness_ms": max(r["lateMaxMs"] for r in rows),
        "worst_case_scheduling_earliness_ms": min(r["lateMinMs"] for r in rows),
        "max_two_arm_enqueue_ms": max(r["pairDeliveryMaxMs"] for r in rows),
        "treatments": treatments,
        "controls": report["extra"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path, nargs="?", default=Path(__file__).with_name("observations.json"))
    args = parser.parse_args()
    print(json.dumps(summarize(json.loads(args.observations.read_text(encoding="utf-8"))), indent=2))
